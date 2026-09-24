"""Headless tests for handwriting_core (mocked — no torch/transformers needed)."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image

import handwriting_core


class TestHandwritingAvailability(unittest.TestCase):
    def test_available_reflects_deps_flag(self):
        self.assertEqual(
            handwriting_core.handwriting_available(),
            handwriting_core._DEPS_AVAILABLE,
        )


class TestExtractHandwriting(unittest.TestCase):
    def setUp(self):
        self._saved = (
            handwriting_core._DEPS_AVAILABLE,
            handwriting_core._processor,
            handwriting_core._model,
            handwriting_core._load_error,
        )

    def tearDown(self):
        (
            handwriting_core._DEPS_AVAILABLE,
            handwriting_core._processor,
            handwriting_core._model,
            handwriting_core._load_error,
        ) = self._saved

    def _install_fakes(self):
        class FakeProcessor:
            def __call__(self, images, return_tensors):
                return type("P", (), {"pixel_values": "pixels"})()

            def batch_decode(self, ids, skip_special_tokens):
                return ["hello from handwriting"]

        class FakeModel:
            def generate(self, pixel_values, max_new_tokens):
                return ["fake ids"]

        handwriting_core._DEPS_AVAILABLE = True
        handwriting_core._processor = FakeProcessor()
        handwriting_core._model = FakeModel()
        handwriting_core._load_error = None

    def test_missing_deps_raises_helpful_error(self):
        handwriting_core._DEPS_AVAILABLE = False
        img = Image.new("RGB", (10, 10))
        with self.assertRaises(RuntimeError) as cm:
            handwriting_core.extract_handwriting(img)
        self.assertIn("torch", str(cm.exception))

    def test_extract_handwriting_pipeline(self):
        self._install_fakes()
        img = Image.new("RGB", (10, 10))
        self.assertEqual(
            handwriting_core.extract_handwriting(img), "hello from handwriting"
        )

    def test_extract_handwriting_accepts_path(self):
        self._install_fakes()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "note.png"
            Image.new("RGB", (20, 20)).save(p)
            out = handwriting_core.extract_handwriting(str(p))
        self.assertEqual(out, "hello from handwriting")


if __name__ == "__main__":
    unittest.main(verbosity=2)
