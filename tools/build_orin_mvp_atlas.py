"""Build Orin's eight-direction atlas from the approved six-frame strips."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.process_sprite_candidate import (
    alpha_bbox,
    chroma_alpha,
    clean_magenta_edge,
    connected_components,
    despill_rgba,
    estimate_background,
)

DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
RAW_ROOT = ROOT / "assets_source/characters/orin/maze2d/raw"
PROCESSED_ROOT = ROOT / "assets_source/characters/orin/maze2d/processed"
OUTPUT = ROOT / "lobby/static/assets/characters/orin/maze2d"
SOURCES = {direction: RAW_ROOT / f"orin_{direction.lower()}.png" for direction in DIRECTIONS}

FRAME_SIZE = 96
BASELINE_EXCLUSIVE = 94
MAX_CHARACTER_SIZE = 88


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _normalize(frame: Image.Image) -> Image.Image:
    rgba = np.asarray(frame.convert("RGBA"))
    left, top, right, bottom = alpha_bbox(rgba[:, :, 3])
    crop = frame.crop((left, top, right, bottom))
    scale = min(MAX_CHARACTER_SIZE / crop.width, MAX_CHARACTER_SIZE / crop.height)
    size = (max(1, round(crop.width * scale)), max(1, round(crop.height * scale)))
    resized = crop.resize(size, Image.Resampling.LANCZOS)
    alpha = np.asarray(resized.getchannel("A"))
    band_top = max(0, alpha.shape[0] - 5)
    foot_y, foot_x = np.nonzero(alpha[band_top:] > 16)
    foot_center = float(foot_x.mean()) if len(foot_x) else (resized.width - 1) / 2
    x = round((FRAME_SIZE - 1) / 2 - foot_center)
    x = max(2, min(FRAME_SIZE - resized.width - 2, x))
    y = BASELINE_EXCLUSIVE - resized.height
    canvas = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    canvas.alpha_composite(resized, (x, y))
    return canvas


def _process_strip(source: Path) -> tuple[list[Image.Image], dict]:
    image = Image.open(source).convert("RGB")
    original_size = image.size
    estimated = estimate_background(image)
    rgb = np.asarray(image)
    alpha = chroma_alpha(rgb, estimated, tolerance=32, estimated=estimated, feather=28)
    components = connected_components(alpha > 32)[:6]
    if len(components) != 6:
        raise ValueError(f"Orin strip must contain six connected character poses: {source}")
    components.sort(key=lambda item: item["left"])
    keyed_sheet = Image.fromarray(despill_rgba(rgb, alpha, estimated))
    frames = []
    metrics = []
    for index, component in enumerate(components):
        keyed = keyed_sheet.crop((
            component["left"], component["top"],
            component["right"], component["bottom"],
        ))
        frame = clean_magenta_edge(_normalize(keyed), estimated)
        clean = np.asarray(frame).copy()
        transparent = clean[:, :, 3] <= 4
        clean[transparent] = 0
        frame = Image.fromarray(clean)
        bbox = frame.getchannel("A").getbbox()
        if bbox is None:
            raise ValueError(f"empty Orin frame: {source} #{index}")
        if bbox[3] != BASELINE_EXCLUSIVE:
            raise ValueError(f"invalid Orin foot anchor: {source} #{index} -> {bbox[3]}")
        data = np.asarray(frame)
        residual = int(np.count_nonzero(
            (data[:, :, 3] > 16) & (data[:, :, 0] > 180) &
            (data[:, :, 2] > 180) & (data[:, :, 1] < 100)
        ))
        frames.append(frame)
        metrics.append({"frame": index, "bbox": list(bbox), "magenta_like_pixels": residual})
    return frames, {
        "source_size": list(original_size),
        "segmentation": "six largest alpha-connected components, sorted left-to-right",
        "estimated_chroma": list(estimated),
        "frames": metrics,
    }


def build(output: Path = OUTPUT, processed_root: Path = PROCESSED_ROOT) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    processed_root.mkdir(parents=True, exist_ok=True)
    atlas = Image.new("RGBA", (FRAME_SIZE * 6, FRAME_SIZE * 8), (0, 0, 0, 0))
    reports = {}
    source_hashes = {}
    south_idle = None
    for row, direction in enumerate(DIRECTIONS):
        source = SOURCES[direction]
        if not source.is_file():
            raise FileNotFoundError(source)
        source_hashes[direction] = _sha256(source)
        frames, report = _process_strip(source)
        reports[direction] = report
        strip = Image.new("RGBA", (FRAME_SIZE * 6, FRAME_SIZE), (0, 0, 0, 0))
        for column, frame in enumerate(frames):
            strip.alpha_composite(frame, (column * FRAME_SIZE, 0))
            atlas.alpha_composite(frame, (column * FRAME_SIZE, row * FRAME_SIZE))
        strip.save(processed_root / f"orin_{direction.lower()}_96.png")
        if direction == "S":
            south_idle = frames[0]

    atlas.save(output / "maze_8dir.png", "PNG", optimize=True)
    directions = {}
    for row, direction in enumerate(DIRECTIONS):
        base = row * 6
        directions[direction] = {
            "row": row,
            "idle": [base, base + 1],
            "walk": list(range(base + 2, base + 6)),
        }
    config = {
        "schema_version": 2,
        "asset_type": "character_maze_8dir",
        "character_id": "orin",
        "image": "maze_8dir.png",
        "frame": {"width": FRAME_SIZE, "height": FRAME_SIZE},
        "sheet": {"width": 576, "height": 768, "columns": 6, "rows": 8},
        "anchor": {"x": 0.5, "y": 1.0},
        "direction_order": list(DIRECTIONS),
        "directions": directions,
        "animations": {"idle": {"fps": 2, "loop": True}, "walk": {"fps": 8, "loop": True}},
        "acceptance": {"status": "mvp_accepted", "small_size_review": True},
    }
    (output / "maze_8dir.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    if south_idle is None:
        raise ValueError("Orin south idle frame is missing")
    avatar = south_idle.resize((128, 128), Image.Resampling.LANCZOS)
    avatar.save(output.parent / "avatar.webp", "WEBP", lossless=True, method=6)
    report = {
        "schema_version": 1,
        "status": "mvp_accepted",
        "non_destructive": True,
        "canvas": [576, 768],
        "frame": [96, 96],
        "foot_anchor_alpha_bottom": BASELINE_EXCLUSIVE,
        "source_sha256": source_hashes,
        "directions": reports,
    }
    (output / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = build()
    print(f"[ok] Orin atlas: {OUTPUT.relative_to(ROOT)} ({result['status']})")
