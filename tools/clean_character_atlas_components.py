"""Remove bottom-edge sprite debris from runtime 96x96 character atlas frames.

The reviewed source sheets remain untouched. This script only cleans generated
runtime atlases by deleting small detached components at the bottom edge.
It fixes common sheet slicing artifacts such as a shoe fragment from the row
above appearing over the next frame's head when previews are enlarged.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
CHARACTER_ROOT = ROOT / "lobby" / "static" / "assets" / "characters"
FRAME = 96


def _components(alpha: Image.Image, threshold: int = 12) -> list[list[tuple[int, int]]]:
    width, height = alpha.size
    pixels = alpha.load()
    visited = bytearray(width * height)
    components: list[list[tuple[int, int]]] = []
    for y in range(height):
        for x in range(width):
            index = y * width + x
            if visited[index] or pixels[x, y] <= threshold:
                continue
            queue: deque[tuple[int, int]] = deque([(x, y)])
            visited[index] = 1
            component: list[tuple[int, int]] = []
            while queue:
                cx, cy = queue.popleft()
                component.append((cx, cy))
                for ny in range(max(0, cy - 1), min(height, cy + 2)):
                    for nx in range(max(0, cx - 1), min(width, cx + 2)):
                        ni = ny * width + nx
                        if visited[ni] or pixels[nx, ny] <= threshold:
                            continue
                        visited[ni] = 1
                        queue.append((nx, ny))
            components.append(component)
    return components


def _clean_bottom_debris(frame: Image.Image) -> tuple[Image.Image, int]:
    rgba = frame.convert("RGBA")
    alpha = rgba.getchannel("A")
    components = _components(alpha)
    removed = 0
    pixels = rgba.load()
    for component in components:
        xs = [point[0] for point in component]
        ys = [point[1] for point in component]
        left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
        width = right - left + 1
        height = bottom - top + 1
        touches_bottom_edge = bottom >= FRAME - 2
        starts_in_lower_band = top >= FRAME - 20
        small_fragment = len(component) <= 520 and height <= 18 and width <= 58
        if not (touches_bottom_edge and starts_in_lower_band and small_fragment):
            continue
        removed += len(component)
        for x, y in component:
            pixels[x, y] = (0, 0, 0, 0)
    return rgba, removed


def clean_atlas(path: Path) -> dict:
    image = Image.open(path).convert("RGBA")
    if image.width % FRAME or image.height % FRAME:
        raise ValueError(f"{path} is not aligned to {FRAME}px frames")
    cleaned = Image.new("RGBA", image.size, (0, 0, 0, 0))
    frame_reports = []
    for row in range(image.height // FRAME):
        for column in range(image.width // FRAME):
            box = (column * FRAME, row * FRAME, (column + 1) * FRAME, (row + 1) * FRAME)
            frame, removed = _clean_bottom_debris(image.crop(box))
            cleaned.alpha_composite(frame, (column * FRAME, row * FRAME))
            if removed:
                frame_reports.append({"row": row, "column": column, "removed_alpha_pixels": removed})

    if path.suffix.lower() == ".webp":
        cleaned.save(path, "WEBP", lossless=True, method=6)
    else:
        cleaned.save(path, optimize=True)
    avatar = cleaned.crop((0, 4 * FRAME, FRAME, 5 * FRAME)).resize((128, 128), Image.Resampling.LANCZOS)
    avatar.save(path.parents[1] / "avatar.webp", "WEBP", lossless=True, method=6)
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "frames_cleaned": frame_reports}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", nargs="*", help="Character IDs to clean. Defaults to every runtime atlas.")
    args = parser.parse_args()

    if args.characters:
        atlas_paths = []
        for character_id in args.characters:
            base = CHARACTER_ROOT / character_id / "maze2d"
            atlas_paths.extend(sorted(base.glob("maze_8dir.*")))
    else:
        atlas_paths = sorted(CHARACTER_ROOT.glob("*/maze2d/maze_8dir.png")) + sorted(
            CHARACTER_ROOT.glob("*/maze2d/maze_8dir.webp")
        )

    reports = [clean_atlas(path) for path in atlas_paths if path.suffix.lower() in {".png", ".webp"}]
    print(json.dumps({"cleaned": reports}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
