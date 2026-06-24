from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.validate_runtime_assets import (
    validate_dream_maze_assets,
    validate_room_assets,
    validate_wearable_assets,
)


class RuntimeAssetTests(unittest.TestCase):
    def test_missing_non_placeholder_asset_fails(self):
        manifest = {
            "schema_version": 1,
            "slots": ["head", "face", "back", "badge", "body_fx", "foot_fx"],
            "items": {
                "missing": {
                    "slot": "head", "compatible_characters": ["*"],
                    "asset": "missing.webp",
                }
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(ValueError, "runtime asset missing"):
                validate_wearable_assets(manifest, Path(temp_dir))

    def test_room_manifest_rejects_missing_asset(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "manifest.json").write_text(
                '{"license":"CC0-1.0","assets":{"floor":"missing.png"}}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "room runtime asset missing"):
                validate_room_assets(root)

    def test_dream_maze_manifest_rejects_missing_model(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "manifest.json").write_text(
                '{"asset_type":"dream_maze_low_poly_models",'
                '"assets":{"tower":{"file":"missing.glb","sha256":"0"}}}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "dream maze runtime asset missing"):
                validate_dream_maze_assets(root, root / "vendor")


if __name__ == "__main__":
    unittest.main()
