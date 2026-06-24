from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

from tools.process_sprite_candidate import CandidateError, process


def arguments(input_path: Path, output_path: Path) -> SimpleNamespace:
    return SimpleNamespace(
        input=input_path,
        output=output_path,
        frames=6,
        source_frame_size=64,
        preview_frame_size=32,
        chroma=(255, 0, 255),
        tolerance=24,
        direction="S",
        trim_to_divisible=False,
    )


class ProcessSpriteCandidateTests(unittest.TestCase):
    def create_strip(self, path: Path, *, width: int = 120, empty: bool = False) -> bytes:
        image = Image.new("RGB", (width, 40), (255, 0, 255))
        if not empty and width % 6 == 0:
            draw = ImageDraw.Draw(image)
            frame_width = width // 6
            for index in range(6):
                left = index * frame_width + 5 + index % 2
                draw.rectangle((left, 8, left + 8, 33), fill=(30, 150, 220))
                draw.rectangle((left + 2, 31, left + 6, 35), fill=(20, 40, 80))
        image.save(path)
        return path.read_bytes()

    def test_six_frames_rgba_background_removal_and_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "candidate.png"
            original = self.create_strip(source)
            output = root / "processed"

            report = process(arguments(source, output))

            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(len(list(output.glob("frame_*.png"))), 6)
            frames = [Image.open(output / f"frame_{i:02d}_{name}.png") for i, name in enumerate(("idle_1", "idle_2", "walk_1", "walk_2", "walk_3", "walk_4"))]
            self.assertTrue(all(frame.mode == "RGBA" for frame in frames))
            self.assertTrue(all(frame.getpixel((0, 0))[3] == 0 for frame in frames))
            self.assertEqual(report["processed"]["baseline_max_error_px"], 0)
            self.assertLessEqual(report["processed"]["center_max_drift_px"], 2)
            self.assertEqual(report["direction"], "S")
            self.assertTrue((output / "aria_south_96.png").is_file())

    def test_invalid_width_fails_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "bad_width.png"
            self.create_strip(source, width=121)
            with self.assertRaisesRegex(CandidateError, "not divisible"):
                process(arguments(source, root / "output"))

    def test_optional_symmetric_trim_preserves_original(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "trim.png"
            inner = root / "inner.png"
            self.create_strip(inner, width=120)
            padded = Image.new("RGB", (122, 40), (255, 0, 255))
            padded.paste(Image.open(inner), (1, 0))
            padded.save(source)
            original = source.read_bytes()
            args = arguments(source, root / "output")
            args.trim_to_divisible = True

            report = process(args)

            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(report["source"]["original_width"], 122)
            self.assertEqual(report["source"]["width"], 120)
            self.assertEqual(report["source"]["horizontal_trim"], [1, 1])

    def test_empty_frame_fails_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "empty.png"
            self.create_strip(source, empty=True)
            with self.assertRaisesRegex(CandidateError, "no non-background pixels"):
                process(arguments(source, root / "output"))

    def test_source_content_touching_cell_edge_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "clipped.png"
            image = Image.new("RGB", (120, 40), (255, 0, 255))
            draw = ImageDraw.Draw(image)
            for index in range(6):
                cell_left = index * 20
                draw.rectangle((cell_left + 5, 8, cell_left + 13, 35), fill=(30, 150, 220))
            draw.rectangle((19, 10, 20, 30), fill=(30, 150, 220))
            image.save(source)

            report = process(arguments(source, root / "output"))

            self.assertEqual(report["source"]["frames_touching_cell_edge"], [0, 1])
            self.assertFalse(report["acceptance"]["no_source_frame_clipping"])
            self.assertFalse(report["acceptance"]["automatic_checks_passed"])


if __name__ == "__main__":
    unittest.main()
