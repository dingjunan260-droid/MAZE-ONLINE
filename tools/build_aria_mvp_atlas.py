"""Build Aria's approved 8-direction MVP atlas without modifying source art."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
SOURCES = {
    "N": "assets_source/characters/default_female/maze2d/N/processed/aria_north_96.png",
    "NE": "assets_source/characters/default_female/maze2d/NE/processed/aria_northeast_96.png",
    "E": "assets_source/characters/default_female/maze2d/SE/processed_v2/aria_southeast_96.png",
    "SE": "assets_source/characters/default_female/maze2d/E/processed_v2/aria_east_96.png",
    "S": "assets_source/characters/default_female/maze2d/S/processed/aria_south_96.png",
    "SW": "assets_source/characters/default_female/maze2d/SW/processed/aria_southwest_96.png",
    "W": "assets_source/characters/default_female/maze2d/W/processed_v2/aria_west_96.png",
    "NW": "assets_source/characters/default_female/maze2d/NW/processed/aria_northwest_96.png",
}
OUTPUT = ROOT / "lobby/static/assets/characters/aria/maze2d"


def build(output: Path = OUTPUT) -> dict:
    atlas = Image.new("RGBA", (576, 768), (0, 0, 0, 0))
    frames = []
    for row, direction in enumerate(DIRECTIONS):
        path = ROOT / SOURCES[direction]
        strip = Image.open(path).convert("RGBA")
        if strip.size != (576, 96):
            raise ValueError(f"{direction} strip must be 576x96, got {strip.size}")
        for column in range(6):
            frame = strip.crop((column * 96, 0, (column + 1) * 96, 96))
            pixels = list(frame.get_flattened_data())
            removed_magenta = sum(
                1 for r, g, b, a in pixels if a and r > 220 and b > 220 and g < 50
            )
            if removed_magenta:
                frame.putdata([
                    (r, g, b, 0) if a and r > 220 and b > 220 and g < 50 else (r, g, b, a)
                    for r, g, b, a in pixels
                ])
            bbox = frame.getchannel("A").getbbox()
            if bbox is None:
                raise ValueError(f"{direction} frame {column} is empty")
            if bbox[3] != 94:
                raise ValueError(f"{direction} frame {column} foot anchor is {bbox[3]}, expected 94")
            atlas.paste(frame, (column * 96, row * 96), frame)
            magenta = sum(
                1 for r, g, b, a in frame.get_flattened_data()
                if a and r > 220 and b > 220 and g < 50
            )
            frames.append({
                "direction": direction, "frame": column, "bbox": list(bbox),
                "magenta": magenta, "removed_magenta": removed_magenta,
            })

    output.mkdir(parents=True, exist_ok=True)
    atlas.save(output / "maze_8dir.webp", "WEBP", lossless=True, method=6)
    avatar = atlas.crop((0, 4 * 96, 96, 5 * 96)).resize((128, 128), Image.Resampling.LANCZOS)
    avatar.save(output.parent / "avatar.webp", "WEBP", lossless=True, method=6)
    directions = {}
    for row, direction in enumerate(DIRECTIONS):
        base = row * 6
        directions[direction] = {"row": row, "idle": [base, base + 1], "walk": list(range(base + 2, base + 6))}
    config = {
        "schema_version": 2, "asset_type": "character_maze_8dir", "character_id": "aria",
        "image": "maze_8dir.webp", "frame": {"width": 96, "height": 96},
        "sheet": {"width": 576, "height": 768, "columns": 6, "rows": 8},
        "anchor": {"x": 0.5, "y": 1.0}, "direction_order": list(DIRECTIONS),
        "directions": directions, "animations": {"idle": {"fps": 2, "loop": True}, "walk": {"fps": 8, "loop": True}},
        "build_sources": SOURCES, "acceptance": {"status": "mvp_accepted", "small_size_review": True},
    }
    (output / "maze_8dir.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "schema_version": 1, "status": "mvp_accepted", "non_destructive": True,
        "canvas": [576, 768], "frame": [96, 96], "foot_anchor_alpha_bottom": 94,
        "empty_frames": 0, "max_magenta_pixels": max(frame["magenta"] for frame in frames),
        "frames": frames,
    }
    (output / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = build()
    print(f"[ok] Aria atlas: {OUTPUT.relative_to(ROOT)} ({result['status']})")
