from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from tools.build_character_sheet_atlases import build_character


class CharacterSheetAtlasTests(unittest.TestCase):
    def test_builds_eight_direction_runtime_atlas(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "candidate.png"
            sheet = Image.new("RGB", (603, 803), (255, 0, 255))
            draw = ImageDraw.Draw(sheet)
            for row in range(8):
                for column in range(6):
                    left = round(column * sheet.width / 6)
                    top = round(row * sheet.height / 8)
                    draw.ellipse((left + 30, top + 20, left + 70, top + 90), fill=(20, 80 + row, 150 + column))
            sheet.save(source)

            report = build_character("test_hero", source, root)

            output = root / "lobby/static/assets/characters/test_hero/maze2d"
            with Image.open(output / "maze_8dir.png") as atlas:
                self.assertEqual(atlas.size, (576, 768))
                self.assertEqual(atlas.mode, "RGBA")
            self.assertEqual(len(report["frames"]), 48)
            self.assertTrue((output.parent / "avatar.webp").is_file())
            self.assertTrue((output / "maze_8dir.json").is_file())


if __name__ == "__main__":
    unittest.main()
