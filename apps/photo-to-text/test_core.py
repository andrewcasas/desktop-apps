"""Headless tests for Photo to Text's OCR core (no GUI, no display, no real Tesseract)."""

import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

import ocr_core

try:
    import pypdf
    PYPDF_AVAILABLE = True
except ImportError:  # pragma: no cover
    PYPDF_AVAILABLE = False


class _FakePytesseract:
    """Stands in for the real pytesseract module (which needs the Tesseract binary)."""

    def __init__(self):
        self.calls = []

    def image_to_string(self, image, lang=None):
        self.calls.append((image, lang))
        return f"TEXT[{lang}]"


class TestLanguages(unittest.TestCase):
    def test_language_mapping(self):
        self.assertEqual(ocr_core.LANGUAGES["english"], "eng")
        self.assertEqual(ocr_core.LANGUAGES["spanish"], "spa")
        self.assertEqual(ocr_core.LANGUAGES["auto"], "eng+spa")

    def test_lang_names_order(self):
        self.assertEqual(ocr_core.LANG_NAMES, ["english", "spanish", "auto"])

    def test_accepted_extensions(self):
        self.assertIn(".png", ocr_core.IMAGE_EXTENSIONS)
        self.assertIn(".webp", ocr_core.IMAGE_EXTENSIONS)
        self.assertIn(".tiff", ocr_core.IMAGE_EXTENSIONS)
        self.assertEqual(ocr_core.PDF_EXTENSIONS, {".pdf"})


class TestExtractText(unittest.TestCase):
    def setUp(self):
        self.fake = _FakePytesseract()
        self._orig = ocr_core.pytesseract
        ocr_core.pytesseract = self.fake

    def tearDown(self):
        ocr_core.pytesseract = self._orig

    def test_extract_uses_language_code(self):
        img = Image.new("RGB", (20, 20))
        out = ocr_core.extract_text(img, lang="spanish")
        self.assertEqual(out, "TEXT[spa]")
        self.assertEqual(self.fake.calls[-1][1], "spa")

    def test_extract_default_auto(self):
        img = Image.new("RGB", (20, 20))
        ocr_core.extract_text(img)
        self.assertEqual(self.fake.calls[-1][1], "eng+spa")

    def test_extract_accepts_path(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.png"
            Image.new("RGB", (10, 10)).save(p)
            out = ocr_core.extract_text(str(p), lang="english")
        self.assertEqual(out, "TEXT[eng]")
        self.assertEqual(self.fake.calls[-1][1], "eng")

    def test_unknown_language_raises(self):
        img = Image.new("RGB", (10, 10))
        with self.assertRaises(ValueError):
            ocr_core.extract_text(img, lang="klingon")

    def test_missing_pytesseract_raises(self):
        ocr_core.pytesseract = None
        img = Image.new("RGB", (10, 10))
        with self.assertRaises(RuntimeError):
            ocr_core.extract_text(img)


@unittest.skipUnless(ocr_core.pdf_available(), "pypdfium2 not installed")
class TestPdf(unittest.TestCase):
    def setUp(self):
        self.fake = _FakePytesseract()
        self._orig = ocr_core.pytesseract
        ocr_core.pytesseract = self.fake
        self.tmp = Path(tempfile.mkdtemp(prefix="phototext_pdf_"))

    def tearDown(self):
        ocr_core.pytesseract = self._orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _single_page_pdf(self):
        p = self.tmp / "one.pdf"
        Image.new("RGB", (200, 200), "white").save(p, "PDF")
        return p

    def _two_page_pdf(self):
        p = self.tmp / "two.pdf"
        w = pypdf.PdfWriter()
        w.add_blank_page(width=612, height=792)
        w.add_blank_page(width=612, height=792)
        with open(p, "wb") as f:
            w.write(f)
        return p

    def test_page_count_single(self):
        self.assertEqual(ocr_core.pdf_page_count(self._single_page_pdf()), 1)

    @unittest.skipUnless(PYPDF_AVAILABLE, "pypdf not installed (multi-page fixture)")
    def test_page_count_multi(self):
        self.assertEqual(ocr_core.pdf_page_count(self._two_page_pdf()), 2)

    def test_render_pdf_page_returns_pil_image(self):
        img = ocr_core.render_pdf_page(self._single_page_pdf(), 0)
        self.assertIsInstance(img, Image.Image)
        self.assertGreater(img.width, 0)

    def test_extract_text_pdf_single_page(self):
        out = ocr_core.extract_text_pdf(self._single_page_pdf(), lang="english")
        self.assertIn("--- Page 1 ---", out)
        self.assertIn("TEXT[eng]", out)

    @unittest.skipUnless(PYPDF_AVAILABLE, "pypdf not installed (multi-page fixture)")
    def test_extract_text_pdf_multi_page(self):
        out = ocr_core.extract_text_pdf(self._two_page_pdf(), lang="spanish")
        self.assertIn("--- Page 1 ---", out)
        self.assertIn("--- Page 2 ---", out)
        self.assertEqual(len(self.fake.calls), 2)
        self.assertEqual(self.fake.calls[0][1], "spa")
        self.assertEqual(self.fake.calls[1][1], "spa")


if __name__ == "__main__":
    unittest.main(verbosity=2)
