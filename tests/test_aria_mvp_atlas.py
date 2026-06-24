from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tools.build_aria_mvp_atlas import ROOT, SOURCES, build


class AriaMVPAtlasTests(unittest.TestCase):
    def test_build_is_non_destructive_and_runtime_ready(self):
        before = {direction: (ROOT / path).read_bytes() for direction, path in SOURCES.items()}
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "aria/maze2d"
            report = build(output)
            self.assertEqual(report["status"], "mvp_accepted")
            self.assertEqual(report["empty_frames"], 0)
            self.assertLessEqual(report["max_magenta_pixels"], 1)
            with Image.open(output / "maze_8dir.webp") as image:
                self.assertEqual(image.size, (576, 768))
            self.assertTrue((output / "maze_8dir.json").is_file())
            self.assertTrue((output.parent / "avatar.webp").is_file())
        after = {direction: (ROOT / path).read_bytes() for direction, path in SOURCES.items()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
