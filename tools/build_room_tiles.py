"""Extract small runtime room textures from the downloaded CC0 cozy asset sheet."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "迷宫项目房间素材/场景整体素材/ishtar_pixels_cozy_pack_1.0/top-down-pack-2.png"
OUTPUT = ROOT / "lobby/static/assets/room"
TILES = {
    "grass_detail": (4, 5),
    "soil_detail": (5, 4),
    "stone_detail": (13, 9),
}
DECOR = {
    "tree_sun": (4, 8, 2, 3),
    "tree_ember": (6, 7, 2, 3),
    "garden_signpost": (5, 6, 2, 1),
}


def build(output: Path = OUTPUT) -> dict:
    source = Image.open(SOURCE).convert("RGBA")
    output.mkdir(parents=True, exist_ok=True)
    assets = {}
    for name, (column, row) in TILES.items():
        tile = source.crop((column * 16, row * 16, column * 16 + 16, row * 16 + 16))
        path = output / f"{name}.png"
        tile.save(path, optimize=True)
        assets[name] = path.name
    for name, (column, row, width, height) in DECOR.items():
        sprite = source.crop((
            column * 16, row * 16,
            (column + width) * 16, (row + height) * 16,
        ))
        path = output / f"{name}.png"
        sprite.save(path, optimize=True)
        assets[name] = path.name
    manifest = {
        "schema_version": 1,
        "source": "Ishtar Pixels cozy assets pack 1.0 / top-down-pack-2.png",
        "license": "CC0-1.0",
        "tile_size": [16, 16],
        "assets": assets,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (output / "LICENSE.txt").write_text(
        "Ishtar Pixels cozy assets pack 1.0\nLicense: CC0 1.0\n"
        "https://creativecommons.org/publicdomain/zero/1.0/\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    result = build()
    print(f"[ok] room tiles: {', '.join(result['assets'].values())}")
