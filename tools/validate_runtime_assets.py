"""Fail startup/CI checks when a manifest points at a missing runtime file."""

from __future__ import annotations

import sys
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lobby.wearables import load_manifest as load_wearables, validate_manifest as validate_wearables
from tools.validate_character_assets import ValidationError, validate_manifest as validate_characters

WEARABLE_ROOT = (ROOT / "lobby/static/assets/wearables").resolve()
ROOM_ROOT = (ROOT / "lobby/static/assets/room").resolve()
DREAM_ROOT = (ROOT / "lobby/static/assets/dream_maze").resolve()
THREE_ROOT = (ROOT / "lobby/static/vendor/three").resolve()


def validate_wearable_assets(manifest: dict, root: Path = WEARABLE_ROOT) -> None:
    validate_wearables(manifest)
    root = root.resolve()
    for item_id, item in manifest.get("items", {}).items():
        asset = item.get("asset")
        if asset is None:
            continue
        path = (root / asset).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"wearable {item_id} asset escapes runtime root")
        if not path.is_file():
            raise ValueError(f"wearable {item_id} runtime asset missing: {path}")


def validate_room_assets(root: Path = ROOM_ROOT) -> None:
    root = root.resolve()
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError("room runtime manifest missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("license") != "CC0-1.0":
        raise ValueError("room runtime assets must declare CC0-1.0")
    for asset_id, relative in manifest.get("assets", {}).items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"room runtime asset missing: {asset_id}")


def validate_dream_maze_assets(
    root: Path = DREAM_ROOT,
    three_root: Path = THREE_ROOT,
) -> None:
    root = root.resolve()
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError("dream maze runtime manifest missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("asset_type") != "dream_maze_low_poly_models":
        raise ValueError("dream maze runtime manifest has an invalid asset_type")
    assets = manifest.get("assets", {})
    if not assets:
        raise ValueError("dream maze runtime manifest has no assets")
    model_root = (root / "models").resolve()
    for asset_id, item in assets.items():
        path = (model_root / item.get("file", "")).resolve()
        if not path.is_relative_to(model_root) or not path.is_file():
            raise ValueError(f"dream maze runtime asset missing: {asset_id}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != item.get("sha256"):
            raise ValueError(f"dream maze runtime asset checksum mismatch: {asset_id}")
    for item in manifest.get("support_assets", []):
        relative = item.get("file", "")
        path = (model_root / relative).resolve()
        if not path.is_relative_to(model_root) or not path.is_file():
            raise ValueError(f"dream maze support asset missing: {relative}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != item.get("sha256"):
            raise ValueError(f"dream maze support asset checksum mismatch: {relative}")

    required_three_files = (
        "three.module.min.js",
        "three.core.min.js",
        "addons/controls/OrbitControls.js",
        "addons/loaders/GLTFLoader.js",
        "addons/utils/BufferGeometryUtils.js",
        "LICENSE.txt",
    )
    three_root = three_root.resolve()
    for relative in required_three_files:
        path = (three_root / relative).resolve()
        if not path.is_relative_to(three_root) or not path.is_file():
            raise ValueError(f"Three.js runtime dependency missing: {relative}")


def main() -> int:
    try:
        validate_characters()
        validate_wearable_assets(load_wearables())
        validate_room_assets()
        validate_dream_maze_assets()
    except (ValidationError, ValueError) as exc:
        print(f"[error] runtime assets invalid: {exc}", file=sys.stderr)
        return 1
    print("[ok] runtime character, wearable, room, and dream maze assets are complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
