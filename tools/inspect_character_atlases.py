from __future__ import annotations

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = ROOT / "lobby" / "static" / "assets" / "characters"
FRAME = 96


def main() -> None:
    paths = sorted(ASSET_ROOT.glob("*/maze2d/maze_8dir.png")) + sorted(
        ASSET_ROOT.glob("*/maze2d/maze_8dir.webp")
    )
    for path in paths:
        image = Image.open(path).convert("RGBA")
        cols = image.width // FRAME
        rows = image.height // FRAME
        suspicious: list[tuple[int, int, int]] = []
        for row in range(rows):
            for col in range(cols):
                alpha = image.crop(
                    (col * FRAME, row * FRAME, (col + 1) * FRAME, (row + 1) * FRAME)
                ).getchannel("A")
                top_pixels = sum(
                    1 for value in alpha.crop((0, 0, FRAME, 18)).getdata() if value > 20
                )
                if top_pixels > 120:
                    suspicious.append((row, col, top_pixels))
        print(path.relative_to(ASSET_ROOT), image.size)
        print("  top-heavy:", suspicious[:24], "count=", len(suspicious))


if __name__ == "__main__":
    main()
