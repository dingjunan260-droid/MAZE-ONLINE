"""Wearable ownership, slot, and character compatibility validation."""

from __future__ import annotations

import json
from pathlib import Path

SLOTS = {"head", "face", "back", "badge", "body_fx", "foot_fx"}
MANIFEST_PATH = Path(__file__).parent / "static" / "assets" / "wearables" / "manifest.json"


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_manifest(manifest: dict) -> None:
    if manifest.get("schema_version") != 1:
        raise ValueError("wearable schema_version must be 1")
    if set(manifest.get("slots", [])) != SLOTS:
        raise ValueError("wearable slots do not match the server slot set")
    for item_id, item in manifest.get("items", {}).items():
        if item.get("slot") not in SLOTS:
            raise ValueError(f"wearable {item_id} has invalid slot")
        if not isinstance(item.get("compatible_characters"), list):
            raise ValueError(f"wearable {item_id} compatibility must be a list")


def equip(
    owned: list[str], equipped: dict[str, str], item_id: str,
    character_id: str, manifest: dict,
) -> dict[str, str]:
    items = manifest.get("items", {})
    item = items.get(item_id)
    if not item:
        raise ValueError("unknown wearable")
    if item_id not in set(owned):
        raise PermissionError("wearable not owned")
    compatible = item.get("compatible_characters", [])
    if "*" not in compatible and character_id not in compatible:
        raise ValueError("wearable incompatible with character")
    slot = item["slot"]
    result = dict(equipped)
    result[slot] = item_id
    return result


def unequip(equipped: dict[str, str], slot: str) -> dict[str, str]:
    if slot not in SLOTS:
        raise ValueError("invalid wearable slot")
    result = dict(equipped)
    result.pop(slot, None)
    return result

