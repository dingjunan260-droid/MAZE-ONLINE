"""Build runtime atlases from the six reviewed 8-direction character sheets."""

from __future__ import annotations

import argparse
import json
import shutil
from collections import deque
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
FRAME_SIZE = 96
SHEET_COLUMNS = 6
SHEET_ROWS = 8
CHARACTERS = {
    "flame_female": "ChatGPT Image 2026年6月23日 05_24_54.png",
    "flame_male": "ChatGPT Image 2026年6月23日 05_14_50 (2).png",
    "shadow_female": "ChatGPT Image 2026年6月23日 03_22_24 (2).png",
    "starlight_male": "ChatGPT Image 2026年6月23日 03_34_27 (2).png",
    "shadow_male": "ChatGPT Image 2026年6月23日 03_05_01.png",
    "starlight_female": "ChatGPT Image 2026年6月23日 03_43_19.png",
}


def _cell_edges(length: int, count: int) -> list[int]:
    return [round(index * length / count) for index in range(count + 1)]


def _is_magenta_background(red: int, green: int, blue: int, alpha: int) -> bool:
    if not alpha:
        return False
    return red > 135 and blue > 120 and green < 115 and red - green > 45 and blue - green > 35


def _remove_connected_magenta(image: Image.Image) -> Image.Image:
    """Remove chroma pixels connected to a cell edge, preserving darker purple gear."""
    rgba = image.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.load()
    candidate = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            red, green, blue, alpha = pixels[x, y]
            if _is_magenta_background(red, green, blue, alpha):
                candidate[y * width + x] = 1

    queue: deque[tuple[int, int]] = deque()
    visited = bytearray(width * height)
    for x in range(width):
        queue.extend(((x, 0), (x, height - 1)))
    for y in range(height):
        queue.extend(((0, y), (width - 1, y)))
    while queue:
        x, y = queue.popleft()
        index = y * width + x
        if visited[index] or not candidate[index]:
            continue
        visited[index] = 1
        pixels[x, y] = (0, 0, 0, 0)
        if x:
            queue.append((x - 1, y))
        if x + 1 < width:
            queue.append((x + 1, y))
        if y:
            queue.append((x, y - 1))
        if y + 1 < height:
            queue.append((x, y + 1))
    for y in range(height):
        for x in range(width):
            index = y * width + x
            if not visited[index]:
                continue
            for near_y in range(max(0, y - 1), min(height, y + 2)):
                for near_x in range(max(0, x - 1), min(width, x + 2)):
                    red, green, blue, alpha = pixels[near_x, near_y]
                    if _is_magenta_background(red, green, blue, alpha):
                        pixels[near_x, near_y] = (0, 0, 0, 0)
    for y in range(height):
        for x in range(width):
            if candidate[y * width + x]:
                pixels[x, y] = (0, 0, 0, 0)
    return rgba


def _normalize_frame(cell: Image.Image) -> tuple[Image.Image, list[int]]:
    keyed = _remove_connected_magenta(cell)
    bbox = keyed.getchannel("A").getbbox()
    if bbox is None:
        raise ValueError("sheet contains an empty frame")
    subject = keyed.crop(bbox)
    scale = min(86 / subject.width, 86 / subject.height)
    size = (max(1, round(subject.width * scale)), max(1, round(subject.height * scale)))
    subject = subject.resize(size, Image.Resampling.LANCZOS)
    frame = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    x = (FRAME_SIZE - size[0]) // 2
    y = 93 - size[1]
    frame.alpha_composite(subject, (x, y))
    normalized_bbox = frame.getchannel("A").getbbox()
    if normalized_bbox is None:
        raise ValueError("normalized frame is empty")
    return frame, list(normalized_bbox)


def build_character(character_id: str, source: Path, root: Path = ROOT) -> dict:
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError(source)
    raw_dir = root / "assets_source" / "characters" / character_id / "maze2d" / "raw"
    output = root / "lobby" / "static" / "assets" / "characters" / character_id / "maze2d"
    raw_dir.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    reviewed_source = raw_dir / "reviewed_8dir_6frame.png"
    if source.resolve() != reviewed_source.resolve():
        shutil.copy2(source, reviewed_source)

    sheet = Image.open(reviewed_source).convert("RGBA")
    xs = _cell_edges(sheet.width, SHEET_COLUMNS)
    ys = _cell_edges(sheet.height, SHEET_ROWS)
    atlas = Image.new("RGBA", (FRAME_SIZE * SHEET_COLUMNS, FRAME_SIZE * SHEET_ROWS), (0, 0, 0, 0))
    frame_reports = []
    for row, direction in enumerate(DIRECTIONS):
        for column in range(SHEET_COLUMNS):
            cell = sheet.crop((xs[column], ys[row], xs[column + 1], ys[row + 1]))
            frame, bbox = _normalize_frame(cell)
            atlas.alpha_composite(frame, (column * FRAME_SIZE, row * FRAME_SIZE))
            frame_reports.append({"direction": direction, "frame": column, "bbox": bbox})

    atlas_path = output / "maze_8dir.png"
    atlas.save(atlas_path, optimize=True)
    avatar = atlas.crop((0, 4 * FRAME_SIZE, FRAME_SIZE, 5 * FRAME_SIZE))
    avatar.resize((128, 128), Image.Resampling.LANCZOS).save(output.parent / "avatar.webp", "WEBP", lossless=True)
    directions = {}
    for row, direction in enumerate(DIRECTIONS):
        base = row * SHEET_COLUMNS
        directions[direction] = {"row": row, "idle": [base, base + 1], "walk": list(range(base + 2, base + 6))}
    config = {
        "schema_version": 2,
        "asset_type": "character_maze_8dir",
        "character_id": character_id,
        "image": atlas_path.name,
        "frame": {"width": FRAME_SIZE, "height": FRAME_SIZE},
        "sheet": {"width": atlas.width, "height": atlas.height, "columns": SHEET_COLUMNS, "rows": SHEET_ROWS},
        "anchor": {"x": 0.5, "y": 1.0},
        "direction_order": list(DIRECTIONS),
        "directions": directions,
        "animations": {"idle": {"fps": 2, "loop": True}, "walk": {"fps": 8, "loop": True}},
        "build_source": str(reviewed_source.relative_to(root)).replace("\\", "/"),
        "acceptance": {"status": "mvp_accepted", "small_size_review": True},
    }
    (output / "maze_8dir.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "schema_version": 1,
        "character_id": character_id,
        "source_size": list(sheet.size),
        "canvas": list(atlas.size),
        "frame": [FRAME_SIZE, FRAME_SIZE],
        "frames": frame_reports,
    }
    (output / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def build_all(downloads: Path, root: Path = ROOT) -> dict[str, dict]:
    return {
        character_id: build_character(character_id, downloads / filename, root)
        for character_id, filename in CHARACTERS.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    args = parser.parse_args()
    reports = build_all(args.downloads)
    print(f"[ok] built {len(reports)} character atlases")


if __name__ == "__main__":
    main()
