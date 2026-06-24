"""Character manifest loading and legacy ID resolution."""

from __future__ import annotations

import json
from pathlib import Path

MANIFEST_PATH = Path(__file__).parent / "static/assets/characters/manifest.json"


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def resolve_character_id(character_id: str | None, manifest: dict | None = None) -> str:
    manifest = manifest or load_manifest()
    requested = str(character_id or manifest["default_character_id"])
    resolved = manifest.get("aliases", {}).get(requested, requested)
    if resolved not in manifest.get("characters", {}):
        raise ValueError("unknown character")
    if manifest["characters"][resolved].get("status") != "mvp_ready":
        return manifest["default_character_id"]
    return resolved
