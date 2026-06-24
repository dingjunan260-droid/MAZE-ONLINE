from __future__ import annotations

import argparse
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHARACTERS = ("default_female", "default_male")
DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def character_directories(character_id: str) -> list[Path]:
    source = ROOT / "assets_source" / "characters" / character_id
    runtime = ROOT / "lobby" / "static" / "assets" / "characters" / character_id
    paths = [
        source / "references",
        source / "lobby",
        source / "portrait",
        source / "effects" / "steady_step",
        runtime / "lobby",
        runtime / "maze2d",
        runtime / "portrait",
    ]
    paths.extend(source / "maze2d" / direction for direction in DIRECTIONS)
    return paths


def required_directories(selected: tuple[str, ...]) -> list[Path]:
    paths = [
        ROOT / "assets_source" / "templates",
        ROOT / "lobby" / "static" / "assets" / "characters" / "shared" / "effects" / "steady_step",
    ]
    for character_id in selected:
        paths.extend(character_directories(character_id))
    return paths


def initialize(selected: tuple[str, ...]) -> tuple[int, int]:
    created = 0
    existing = 0
    for path in required_directories(selected):
        relative = path.relative_to(ROOT)
        if path.is_dir():
            existing += 1
            print(f"[exists]  {relative}")
            continue
        if path.exists():
            raise RuntimeError(f"Expected a directory but found a file: {relative}")
        path.mkdir(parents=True, exist_ok=False)
        created += 1
        print(f"[created] {relative}")
    for character_id in CHARACTERS:
        if character_id not in selected:
            print(f"[skipped] assets for {character_id}")
    return created, existing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create MazeOnline character source and runtime asset directories."
    )
    parser.add_argument(
        "--character",
        choices=CHARACTERS,
        help="Initialize only one character tree; shared directories are always created.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    selected = (args.character,) if args.character else CHARACTERS
    created, existing = initialize(selected)
    print(f"Summary: created={created}, existing={existing}, files_overwritten=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
