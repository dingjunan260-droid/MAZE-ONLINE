"""Validate the data-driven character manifest and runtime assets."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = (ROOT / "lobby/static/assets/characters").resolve()
MANIFEST_PATH = ASSET_ROOT / "manifest.json"
SHARED_IDS_PATH = ROOT / "lobby/shared_ids.json"
DIRECTIONS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
REQUIRED_CHARACTER_FIELDS = {"avatar", "maze2d", "skill", "lobby", "roomview"}


class ValidationError(Exception):
    pass


def unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle, object_pairs_hook=unique_object_pairs)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        raise ValidationError(f"Cannot load JSON {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationError(f"JSON root must be an object: {path}")
    return data


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def resolve_asset_path(relative_path: str, label: str) -> Path:
    expect(isinstance(relative_path, str) and relative_path, f"{label}: asset path must be a string")
    candidate = (ASSET_ROOT / relative_path).resolve()
    expect(candidate.is_relative_to(ASSET_ROOT), f"{label}: asset path escapes character root")
    return candidate


def validate_maze_config(data: dict[str, Any], label: str) -> None:
    expect(data.get("schema_version") == 2, f"{label}: schema_version must be 2")
    expect(data.get("frame") == {"width": 96, "height": 96}, f"{label}: frame must be 96x96")
    expect(data.get("anchor") == {"x": 0.5, "y": 1.0}, f"{label}: invalid foot anchor")
    expect(data.get("direction_order") == DIRECTIONS, f"{label}: direction order is invalid")
    expect(set(data.get("animations", {})) >= {"idle", "walk"}, f"{label}: idle/walk animations required")
    covered = []
    for row, direction in enumerate(DIRECTIONS):
        entry = data.get("directions", {}).get(direction, {})
        base = row * 6
        expect(entry.get("row") == row, f"{label}: invalid {direction} row")
        expect(entry.get("idle") == [base, base + 1], f"{label}: invalid {direction} idle frames")
        expect(entry.get("walk") == list(range(base + 2, base + 6)), f"{label}: invalid {direction} walk frames")
        covered.extend(entry["idle"] + entry["walk"])
    expect(covered == list(range(48)), f"{label}: atlas must cover 48 frames")


def validate_manifest() -> tuple[int, int]:
    manifest = load_json(MANIFEST_PATH)
    shared = load_json(SHARED_IDS_PATH)
    expect(manifest.get("schema_version") == 2, "manifest: schema_version must be 2")
    characters = manifest.get("characters", {})
    expect(set(characters) >= {"aria", "orin"}, "manifest: aria and orin are required")
    expect(manifest.get("default_character_id") == "aria", "manifest: aria must be default")
    pending = ready = 0
    for character_id, character in characters.items():
        label = f"character {character_id}"
        expect(character_id in shared.get("characters", {}), f"{label}: missing shared ID")
        expect(REQUIRED_CHARACTER_FIELDS <= set(character), f"{label}: missing data sections")
        expect(character["skill"].get("id") in shared.get("skills", {}), f"{label}: unknown skill")
        for section in ("avatar", "maze2d", "lobby", "roomview"):
            expect(character[section].get("fallback"), f"{label}.{section}: fallback is required")
        status = character.get("status")
        expect(status in {"mvp_ready", "placeholder"}, f"{label}: invalid status")
        if status == "placeholder":
            pending += 1
            continue
        ready += 1
        atlas = resolve_asset_path(character["maze2d"].get("atlas"), f"{label}.maze2d.atlas")
        animation = resolve_asset_path(character["maze2d"].get("animation"), f"{label}.maze2d.animation")
        expect(atlas.is_file(), f"{label}: missing runtime atlas {atlas}")
        expect(animation.is_file(), f"{label}: missing animation JSON {animation}")
        with Image.open(atlas) as image:
            expect(image.size == (576, 768), f"{label}: atlas must be 576x768")
        validate_maze_config(load_json(animation), f"{label} maze config")
    return pending, ready


def main() -> int:
    try:
        pending, ready = validate_manifest()
    except ValidationError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    print(f"[ok] character assets valid: pending={pending}, ready={ready}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
