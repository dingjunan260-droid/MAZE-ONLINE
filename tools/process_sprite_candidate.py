from __future__ import annotations

import argparse
import colorsys
import json
import math
from collections import Counter, deque
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


FRAME_NAMES = ("idle_1", "idle_2", "walk_1", "walk_2", "walk_3", "walk_4")
DIRECTION_SLUGS = {
    "N": "north",
    "NE": "northeast",
    "E": "east",
    "SE": "southeast",
    "S": "south",
    "SW": "southwest",
    "W": "west",
    "NW": "northwest",
}


class CandidateError(ValueError):
    pass


def parse_hex_color(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) != 6:
        raise argparse.ArgumentTypeError("chroma color must use #RRGGBB")
    try:
        return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("chroma color must use #RRGGBB") from exc


def estimate_background(image: Image.Image) -> tuple[int, int, int]:
    rgb = np.asarray(image.convert("RGB"))
    border = np.concatenate((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]), axis=0)
    quantized = (border // 4) * 4
    color, _ = Counter(map(tuple, quantized.tolist())).most_common(1)[0]
    distances = np.linalg.norm(border.astype(np.int16) - np.array(color), axis=1)
    close = border[distances <= max(12, float(np.percentile(distances, 60)))]
    if not close.size:
        close = border
    return tuple(int(round(value)) for value in np.median(close, axis=0))


def chroma_alpha(
    rgb: np.ndarray,
    chroma: tuple[int, int, int],
    tolerance: int,
    estimated: tuple[int, int, int] | None = None,
    feather: int = 28,
) -> np.ndarray:
    pixels = rgb.astype(np.float32)
    distance = np.linalg.norm(pixels - np.array(chroma, dtype=np.float32), axis=2)
    if estimated is not None:
        estimated_distance = np.linalg.norm(pixels - np.array(estimated, dtype=np.float32), axis=2)
        distance = np.minimum(distance, estimated_distance)
    alpha = np.clip((distance - tolerance) / max(1, feather), 0.0, 1.0)
    red, green, blue = (rgb[:, :, index].astype(np.int16) for index in range(3))
    magenta_family = (
        (red > 120) & (blue > 120) &
        (red > green * 1.45) & (blue > green * 1.45) &
        (np.abs(red - blue) < 96)
    )
    alpha[border_connected_mask(magenta_family)] = 0.0
    return np.rint(alpha * 255).astype(np.uint8)


def border_connected_mask(candidate: np.ndarray) -> np.ndarray:
    """Return candidate pixels connected to the frame boundary."""
    height, width = candidate.shape
    connected = np.zeros_like(candidate, dtype=bool)
    queue: deque[tuple[int, int]] = deque()
    for x in range(width):
        if candidate[0, x]:
            connected[0, x] = True
            queue.append((0, x))
        if candidate[height - 1, x] and not connected[height - 1, x]:
            connected[height - 1, x] = True
            queue.append((height - 1, x))
    for y in range(height):
        if candidate[y, 0] and not connected[y, 0]:
            connected[y, 0] = True
            queue.append((y, 0))
        if candidate[y, width - 1] and not connected[y, width - 1]:
            connected[y, width - 1] = True
            queue.append((y, width - 1))
    while queue:
        y, x = queue.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < height and 0 <= nx < width and candidate[ny, nx] and not connected[ny, nx]:
                connected[ny, nx] = True
                queue.append((ny, nx))
    return connected


def despill_rgba(
    rgb: np.ndarray,
    alpha: np.ndarray,
    chroma: tuple[int, int, int],
) -> np.ndarray:
    result = rgb.astype(np.float32).copy()
    a = alpha.astype(np.float32) / 255.0
    edge = (a > 0.04) & (a < 0.995)
    safe_alpha = np.maximum(a, 0.04)[..., None]
    unblended = (result - np.array(chroma, dtype=np.float32) * (1.0 - a[..., None])) / safe_alpha
    result[edge] = np.clip(unblended[edge], 0, 255)
    result[alpha == 0] = 0
    return np.dstack((np.rint(result).astype(np.uint8), alpha))


def alpha_bbox(alpha: np.ndarray, threshold: int = 16) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(alpha > threshold)
    if not len(xs):
        raise CandidateError("frame contains no non-background pixels")
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def connected_components(mask: np.ndarray) -> list[dict[str, int]]:
    height, width = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    components: list[dict[str, int]] = []
    for y, x in zip(*np.nonzero(mask & ~visited)):
        if visited[y, x]:
            continue
        queue = deque([(int(y), int(x))])
        visited[y, x] = True
        area = 0
        min_x = max_x = int(x)
        min_y = max_y = int(y)
        while queue:
            cy, cx = queue.popleft()
            area += 1
            min_x, max_x = min(min_x, cx), max(max_x, cx)
            min_y, max_y = min(min_y, cy), max(max_y, cy)
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    queue.append((ny, nx))
        components.append({
            "area": area, "left": min_x, "top": min_y,
            "right": max_x + 1, "bottom": max_y + 1,
        })
    return sorted(components, key=lambda item: item["area"], reverse=True)


def analyze_frame(rgba: np.ndarray, frame_width: int) -> dict[str, Any]:
    alpha = rgba[:, :, 3]
    left, top, right, bottom = alpha_bbox(alpha)
    mask = alpha > 16
    components = connected_components(alpha > 32)
    chroma_like = (
        (rgba[:, :, 0] > 170) & (rgba[:, :, 2] > 170) &
        (rgba[:, :, 1] < 110) & (alpha > 32)
    )
    foot_band = mask[max(top, bottom - 4):bottom, left:right]
    foot_xs = np.nonzero(foot_band)[1] + left
    foot_center = float(foot_xs.mean()) if len(foot_xs) else (left + right - 1) / 2
    detached = [item for item in components[1:] if item["area"] >= 24]
    baked_shadow = any(
        item["bottom"] >= bottom - 3 and item["right"] - item["left"] >= (right - left) * 0.22
        for item in detached
    )
    frame_height = rgba.shape[0]
    edge_contacts = {
        "left": left <= 1,
        "right": right >= frame_width - 1,
        "top": top <= 1,
        "bottom": bottom >= frame_height - 1,
    }
    return {
        "bbox": [left, top, right, bottom],
        "width": right - left,
        "height": bottom - top,
        "foot_bottom": bottom - 1,
        "foot_center_x": round(foot_center, 3),
        "center_x": round((left + right - 1) / 2, 3),
        "center_offset_x": round((left + right - 1) / 2 - (frame_width - 1) / 2, 3),
        "nontransparent_pixels": int(np.count_nonzero(alpha)),
        "magenta_like_pixels": int(np.count_nonzero(chroma_like)),
        "component_count": len(components),
        "detached_component_count": len(detached),
        "baked_shadow_suspected": baked_shadow,
        "edge_contacts": edge_contacts,
        "touches_frame_edge": any(edge_contacts.values()),
    }


def normalize_frame(
    rgba: Image.Image,
    target_size: int,
    target_height: int,
    baseline: int,
) -> Image.Image:
    array = np.asarray(rgba)
    left, top, right, bottom = alpha_bbox(array[:, :, 3])
    crop = rgba.crop((left, top, right, bottom))
    scale = target_height / crop.height
    resized_width = max(1, round(crop.width * scale))
    if resized_width > target_size - 8:
        scale = (target_size - 8) / crop.width
        target_height = max(1, round(crop.height * scale))
        resized_width = target_size - 8
    resized = crop.resize((resized_width, target_height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
    x = round((target_size - resized_width) / 2)
    y = baseline - target_height + 1
    if y < 0 or y + target_height > target_size:
        raise CandidateError("normalized character does not fit the target frame")
    canvas.alpha_composite(resized, (x, y))
    return canvas


def magenta_edge_mask(rgba: np.ndarray, chroma: tuple[int, int, int]) -> np.ndarray:
    alpha = rgba[:, :, 3]
    near_transparent = alpha == 0
    for _ in range(2):
        expanded = near_transparent.copy()
        expanded[1:] |= near_transparent[:-1]
        expanded[:-1] |= near_transparent[1:]
        expanded[:, 1:] |= near_transparent[:, :-1]
        expanded[:, :-1] |= near_transparent[:, 1:]
        near_transparent = expanded
    red, green, blue = (rgba[:, :, index].astype(np.int16) for index in range(3))
    magenta_family = (
        (red > 60) & (blue > 60) &
        (red > green * 1.3) & (blue > green * 1.3)
    )
    distance = np.linalg.norm(
        rgba[:, :, :3].astype(np.float32) - np.array(chroma, dtype=np.float32), axis=2
    )
    return near_transparent & magenta_family & (distance < 185) & (alpha > 0)


def clean_magenta_edge(image: Image.Image, chroma: tuple[int, int, int]) -> Image.Image:
    rgba = np.asarray(image.convert("RGBA")).copy()
    for _ in range(4):
        fringe = magenta_edge_mask(rgba, chroma)
        if not np.any(fringe):
            break
        rgba[fringe] = 0
    return Image.fromarray(rgba)


def sheet(frames: list[Image.Image], frame_size: int) -> Image.Image:
    output = Image.new("RGBA", (frame_size * len(frames), frame_size), (0, 0, 0, 0))
    for index, frame in enumerate(frames):
        output.alpha_composite(frame, (index * frame_size, 0))
    return output


def blue_headband_pixels(frame: Image.Image) -> int:
    rgb = np.asarray(frame.convert("RGBA"))
    upper = rgb[:45]
    r, g, b, a = (upper[:, :, index] for index in range(4))
    blue = (a > 40) & (b > 90) & (b > r * 1.08) & (g > r * 0.75)
    return int(np.count_nonzero(blue))


def frame_distance(first: Image.Image, second: Image.Image) -> float:
    a = np.asarray(first.convert("RGBA"), dtype=np.float32) / 255.0
    b = np.asarray(second.convert("RGBA"), dtype=np.float32) / 255.0
    return float(np.sqrt(np.mean((a - b) ** 2)))


def save_gif(frames: list[Image.Image], path: Path, duration: int) -> None:
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=0,
        disposal=2,
    )


def background_report(image: Image.Image, chroma: tuple[int, int, int], tolerance: int) -> dict[str, Any]:
    rgb = np.asarray(image.convert("RGB"))
    border = np.concatenate((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]), axis=0)
    distances = np.linalg.norm(border.astype(np.float32) - np.array(chroma), axis=1)
    near = border[distances <= tolerance]
    if not near.size:
        near = border[np.argsort(distances)[:max(1, len(border) // 10)]]
    dominant, count = Counter(map(tuple, rgb.reshape(-1, 3).tolist())).most_common(1)[0]
    return {
        "dominant_rgb": list(dominant),
        "dominant_hex": "#" + "".join(f"{value:02X}" for value in dominant),
        "dominant_pixel_count": count,
        "border_near_chroma_min_rgb": near.min(axis=0).astype(int).tolist(),
        "border_near_chroma_max_rgb": near.max(axis=0).astype(int).tolist(),
        "border_distance_p95": round(float(np.percentile(distances, 95)), 3),
    }


def process(args: argparse.Namespace) -> dict[str, Any]:
    input_path = args.input.resolve()
    output_path = args.output.resolve()
    if not input_path.is_file():
        raise CandidateError(f"input file does not exist: {input_path}")
    image = Image.open(input_path).convert("RGB")
    original_dimensions = image.size
    if args.frames != 6:
        raise CandidateError("this V2 South candidate tool requires exactly 6 frames")
    if image.width % args.frames:
        if not getattr(args, "trim_to_divisible", False):
            raise CandidateError(f"image width {image.width} is not divisible by {args.frames}")
        excess = image.width % args.frames
        trim_left = excess // 2
        trim_right = excess - trim_left
        image = image.crop((trim_left, 0, image.width - trim_right, image.height))
    else:
        trim_left = trim_right = 0
    frame_width = image.width // args.frames
    direction = getattr(args, "direction", "S").upper()
    if direction not in DIRECTION_SLUGS:
        raise CandidateError(f"unsupported direction: {direction}")
    output_stem = f"aria_{DIRECTION_SLUGS[direction]}"
    estimated = estimate_background(image)
    chroma = args.chroma if args.chroma is not None else estimated
    original_stat = input_path.stat()
    source_rgba: list[Image.Image] = []
    source_metrics: list[dict[str, Any]] = []
    for index in range(args.frames):
        rgb_frame = np.asarray(image.crop((index * frame_width, 0, (index + 1) * frame_width, image.height)))
        alpha = chroma_alpha(rgb_frame, chroma, args.tolerance, estimated=estimated)
        rgba = despill_rgba(rgb_frame, alpha, estimated)
        source_metrics.append({"index": index, "name": FRAME_NAMES[index], **analyze_frame(rgba, frame_width)})
        source_rgba.append(Image.fromarray(rgba))

    source_heights = [item["height"] for item in source_metrics]
    clipped_source_frames = [
        item["index"] for item in source_metrics if item["touches_frame_edge"]
    ]
    target_height = min(args.source_frame_size - 28, round(float(np.median(source_heights))))
    baseline = args.source_frame_size - 14
    normalized = [
        clean_magenta_edge(
            normalize_frame(frame, args.source_frame_size, target_height, baseline),
            estimated,
        )
        for frame in source_rgba
    ]
    previews = [
        frame.resize((args.preview_frame_size, args.preview_frame_size), Image.Resampling.LANCZOS)
        for frame in normalized
    ]
    output_path.mkdir(parents=True, exist_ok=True)
    for index, frame in enumerate(normalized):
        frame.save(output_path / f"frame_{index:02d}_{FRAME_NAMES[index]}.png")
    sheet(normalized, args.source_frame_size).save(output_path / f"{output_stem}_256.png")
    sheet(previews, args.preview_frame_size).save(output_path / f"{output_stem}_96.png")
    save_gif(previews[:2], output_path / f"{output_stem}_idle_preview.gif", 420)
    save_gif(previews[2:], output_path / f"{output_stem}_walk_preview.gif", 140)

    processed_metrics = []
    preview_metrics = []
    preview_headbands = []
    magenta_edge_pixels = []
    for index, (frame, preview) in enumerate(zip(normalized, previews)):
        processed_metrics.append({"index": index, "name": FRAME_NAMES[index], **analyze_frame(np.asarray(frame), args.source_frame_size)})
        preview_metrics.append({"index": index, "name": FRAME_NAMES[index], **analyze_frame(np.asarray(preview), args.preview_frame_size)})
        preview_headbands.append(blue_headband_pixels(preview))
        magenta_edge_pixels.append(int(np.count_nonzero(magenta_edge_mask(np.asarray(frame), estimated))))
    baselines = [item["foot_bottom"] for item in processed_metrics]
    heights = [item["height"] for item in processed_metrics]
    centers = [item["center_x"] for item in processed_metrics]
    adjacent_walk = [frame_distance(previews[index], previews[index + 1]) for index in range(2, 5)]
    loop_distance = frame_distance(previews[5], previews[2])
    idle_distance = frame_distance(previews[0], previews[1])
    loop_threshold = max(adjacent_walk) * 1.35 if adjacent_walk else 0
    report = {
        "schema_version": 1,
        "direction": direction,
        "input": str(input_path),
        "input_unchanged": {
            "size": original_stat.st_size,
            "mtime_ns": original_stat.st_mtime_ns,
        },
        "source": {
            "mode": image.mode,
            "original_width": original_dimensions[0],
            "original_height": original_dimensions[1],
            "width": image.width,
            "height": image.height,
            "horizontal_trim": [trim_left, trim_right],
            "frames": args.frames,
            "divisible": image.width % args.frames == 0,
            "frame_width": frame_width,
            "estimated_chroma_rgb": list(estimated),
            "used_chroma_rgb": list(chroma),
            "tolerance": args.tolerance,
            "background": background_report(image, chroma, args.tolerance),
            "frames_data": source_metrics,
            "height_range": [min(source_heights), max(source_heights)],
            "width_range": [min(item["width"] for item in source_metrics), max(item["width"] for item in source_metrics)],
            "center_offset_range": [min(item["center_offset_x"] for item in source_metrics), max(item["center_offset_x"] for item in source_metrics)],
            "baked_shadow_suspected": any(item["baked_shadow_suspected"] for item in source_metrics),
            "frames_touching_cell_edge": clipped_source_frames,
            "all_frames_inside_cell_bounds": not clipped_source_frames,
        },
        "processing": {
            "source_frame_size": args.source_frame_size,
            "preview_frame_size": args.preview_frame_size,
            "normalized_character_height": target_height,
            "source_baseline_y": baseline,
            "method": "RGB distance alpha, feathered chroma unmix/despill, bbox scale, centered foot baseline",
        },
        "processed": {
            "frames_data": processed_metrics,
            "preview_frames_data": preview_metrics,
            "baseline_max_error_px": max(baselines) - min(baselines),
            "height_max_difference_px": max(heights) - min(heights),
            "center_max_drift_px": round(max(centers) - min(centers), 3),
            "all_frames_nonempty": all(item["nontransparent_pixels"] > 0 for item in processed_metrics),
            "magenta_like_pixels_total": sum(item["magenta_like_pixels"] for item in processed_metrics),
            "magenta_edge_pixels": magenta_edge_pixels,
            "magenta_edge_pixels_total": sum(magenta_edge_pixels),
            "preview_blue_headband_pixels": preview_headbands,
            "preview_blue_headband_visible_all_frames": all(count >= 2 for count in preview_headbands),
            "walk_adjacent_distances": [round(value, 5) for value in adjacent_walk],
            "idle_loop_distance": round(idle_distance, 5),
            "walk_loop_distance": round(loop_distance, 5),
            "walk_loop_jump_suspected": loop_distance > loop_threshold,
            "preview_baseline_max_error_px": max(item["foot_bottom"] for item in preview_metrics) - min(item["foot_bottom"] for item in preview_metrics),
            "preview_height_max_difference_px": max(item["height"] for item in preview_metrics) - min(item["height"] for item in preview_metrics),
            "preview_center_max_drift_px": round(max(item["center_x"] for item in preview_metrics) - min(item["center_x"] for item in preview_metrics), 3),
        },
        "acceptance": {
            "baseline_error_le_1": max(baselines) - min(baselines) <= 1,
            "height_difference_le_3": max(heights) - min(heights) <= 3,
            "center_drift_le_2": max(centers) - min(centers) <= 2,
            "no_large_magenta_residue": sum(magenta_edge_pixels) < 10,
            "no_source_frame_clipping": not clipped_source_frames,
        },
        "manual_review_required": [
            "view angle suitability",
            "idle and walk motion quality",
            "outline quality on target game backgrounds"
        ],
    }
    report["acceptance"]["automatic_checks_passed"] = all(
        report["acceptance"][key]
        for key in (
            "baseline_error_le_1",
            "height_difference_le_3",
            "center_drift_le_2",
            "no_large_magenta_residue",
            "no_source_frame_clipping",
        )
    )
    if clipped_source_frames:
        report["manual_review_required"].append(
            f"source content touches cell edges in frames: {clipped_source_frames}"
        )
    (output_path / f"{output_stem}_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    final_stat = input_path.stat()
    if (final_stat.st_size, final_stat.st_mtime_ns) != (original_stat.st_size, original_stat.st_mtime_ns):
        raise CandidateError("input image changed during processing")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Process one six-frame chroma-keyed character candidate strip.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=6)
    parser.add_argument("--direction", choices=tuple(DIRECTION_SLUGS), default="S")
    parser.add_argument("--source-frame-size", type=int, default=256)
    parser.add_argument("--preview-frame-size", type=int, default=96)
    parser.add_argument("--chroma", type=parse_hex_color)
    parser.add_argument("--tolerance", type=int, default=32)
    parser.add_argument(
        "--trim-to-divisible",
        action="store_true",
        help="symmetrically trim the minimum outer pixels needed for equal-width cells",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        report = process(args)
    except (CandidateError, OSError) as exc:
        print(f"[error] {exc}")
        return 1
    source = report["source"]
    processed = report["processed"]
    print(f"[ok] source={source['width']}x{source['height']} frame={source['frame_width']}x{source['height']}")
    print(f"[ok] chroma={source['used_chroma_rgb']} tolerance={source['tolerance']}")
    print(
        "[metrics] baseline_error={baseline} height_difference={height} center_drift={center}".format(
            baseline=processed["baseline_max_error_px"],
            height=processed["height_max_difference_px"],
            center=processed["center_max_drift_px"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
