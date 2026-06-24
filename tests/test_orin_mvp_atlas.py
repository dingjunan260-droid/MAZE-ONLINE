from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.build_orin_mvp_atlas import SOURCES, build


class OrinMVPAtlasTests(unittest.TestCase):
    def test_build_is_non_destructive_and_runtime_ready(self):
        before = {direction: path.read_bytes() for direction, path in SOURCES.items()}
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            report = build(root / "runtime/maze2d", root / "processed")
            self.assertEqual(report["status"], "mvp_accepted")
            with Image.open(root / "runtime/maze2d/maze_8dir.png") as image:
                self.assertEqual(image.size, (576, 768))
            self.assertTrue((root / "runtime/maze2d/maze_8dir.json").is_file())
            self.assertTrue((root / "runtime/avatar.webp").is_file())
        self.assertEqual(before, {direction: path.read_bytes() for direction, path in SOURCES.items()})


if __name__ == "__main__":
    unittest.main()
