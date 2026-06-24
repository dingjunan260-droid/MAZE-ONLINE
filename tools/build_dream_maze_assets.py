"""Build the small, web-facing GLB subset used by the dream-maze MVP."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "lobby/static/assets/dream_maze/models"
KENNEY = ROOT / "assets_source/third_party/raw/kenney/platformer-kit/Models/GLB format"
DEFAULT_QUATERNIUS_ZIP = Path(r"E:\素材库\Ultimate Platformer Pack-glb.zip")

KENNEY_MODELS = {
    "path_block": "block-grass.glb",
    "moving_block": "block-moving-blue.glb",
}
QUATERNIUS_MODELS = {
    "tower": "Tower.glb",
    "small_bridge": "Small Bridge.glb",
    "goal_flag": "Goal Flag.glb",
    "rock": "Rock.glb",
    "cloud": "Cloud.glb",
}
KENNEY_TEXTURES = ("Textures/colormap.png",)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(quaternius_zip: Path = DEFAULT_QUATERNIUS_ZIP, output: Path = OUTPUT) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    assets: dict[str, dict] = {}

    for asset_id, filename in KENNEY_MODELS.items():
        source = KENNEY / filename
        if not source.is_file():
            raise FileNotFoundError(source)
        destination = output / filename
        shutil.copy2(source, destination)
        assets[asset_id] = {
            "file": filename,
            "source": "Kenney Platformer Kit",
            "license": "CC0-1.0",
            "sha256": _sha256(destination),
        }

    support_assets = []
    for relative in KENNEY_TEXTURES:
        source = KENNEY / relative
        if not source.is_file():
            raise FileNotFoundError(source)
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        support_assets.append({"file": relative, "sha256": _sha256(destination)})

    if not quaternius_zip.is_file():
        raise FileNotFoundError(quaternius_zip)
    with zipfile.ZipFile(quaternius_zip) as archive:
        names = set(archive.namelist())
        for asset_id, filename in QUATERNIUS_MODELS.items():
            if filename not in names:
                raise FileNotFoundError(f"{filename} missing from {quaternius_zip}")
            destination = output / filename.replace(" ", "_").lower()
            destination.write_bytes(archive.read(filename))
            assets[asset_id] = {
                "file": destination.name,
                "source": "Quaternius Ultimate Platformer Pack",
                "license": "CC0-1.0",
                "sha256": _sha256(destination),
            }

    manifest = {
        "schema_version": 1,
        "asset_type": "dream_maze_low_poly_models",
        "assets": assets,
        "support_assets": support_assets,
        "notes": "Selected runtime subset only; source archives remain unchanged.",
    }
    manifest_path = output.parent / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (output.parent / "LICENSES.md").write_text(
        "# Dream Maze runtime licenses\n\n"
        "- Kenney Platformer Kit — CC0 1.0.\n"
        "- Quaternius Ultimate Platformer Pack — CC0 1.0.\n"
        "- Three.js — MIT License (see `/static/vendor/three/LICENSE.txt`).\n",
        encoding="utf-8",
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quaternius-zip", type=Path, default=DEFAULT_QUATERNIUS_ZIP)
    args = parser.parse_args()
    manifest = build(args.quaternius_zip)
    print(f"[ok] dream maze models: {len(manifest['assets'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
