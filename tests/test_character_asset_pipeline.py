from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import init_character_asset_dirs as initializer
from tools import validate_character_assets as validator


class CharacterAssetPipelineTests(unittest.TestCase):
    def test_initializer_is_idempotent_and_preserves_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with mock.patch.object(initializer, "ROOT", root):
                first = initializer.initialize(("default_female",))
                sentinel = root / "assets_source" / "characters" / "default_female" / "lobby" / "keep.txt"
                sentinel.write_text("do not overwrite", encoding="utf-8")
                second = initializer.initialize(("default_female",))

            self.assertGreater(first[0], 0)
            self.assertEqual(second[0], 0)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "do not overwrite")

    def test_manifest_has_ready_characters_and_no_invalid_entries(self) -> None:
        pending, ready = validator.validate_manifest()
        manifest = validator.load_json(validator.MANIFEST_PATH)
        self.assertEqual(pending + ready, len(manifest["characters"]))
        self.assertGreaterEqual(ready, 2)

    def test_ready_manifest_rejects_missing_assets(self) -> None:
        manifest = validator.load_json(validator.MANIFEST_PATH)
        manifest["characters"]["aria"]["maze2d"]["atlas"] = "aria/maze2d/missing.webp"
        with tempfile.TemporaryDirectory() as temp_dir:
            manifest_path = Path(temp_dir) / "manifest.json"
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            with mock.patch.object(validator, "MANIFEST_PATH", manifest_path):
                with self.assertRaises(validator.ValidationError):
                    validator.validate_manifest()


if __name__ == "__main__":
    unittest.main()
