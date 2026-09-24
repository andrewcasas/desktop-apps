"""Core OCR logic for Photo to Text (no GUI dependencies).

Kept separate from the Tkinter UI so the OCR logic can be unit-tested
headlessly and reused later (e.g. inside NotaBrain). Pure logic — Tesseract
is invoked through ``pytesseract``, and PDFs are read through ``pypdfium2``.
"""

from __future__ import annotations

from pathlib import Path

try:
    import pytesseract
except ImportError:  # pragma: no cover - exercised via the missing-dep tests
    pytesseract = None

try:
    import pypdfium2 as pdfium
except ImportError:  # pragma: no cover
    pdfium = None

# Image formats we accept (matched case-insensitively).
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

# PDF documents (read via pypdfium2; no system dependencies).
PDF_EXTENSIONS = {".pdf"}

# User-facing language choices -> Tesseract language codes.
# "auto" runs English + Spanish together (Tesseract reads both at once), which
# is the closest thing to auto-detection without a separate language model.
LANGUAGES = {
    "english": "eng",
    "spanish": "spa",
    "auto": "eng+spa",
}

# Order shown in the UI.
LANG_NAMES = ["english", "spanish", "auto"]

# Render scales for PDF pages. pdfium's base DPI is ~72, so scale 3.0 ≈ 216 DPI
# (a good OCR sweet spot) and 1.5 ≈ 108 DPI (snappy on-screen preview).
PDF_RENDER_SCALE = 3.0
PDF_PREVIEW_SCALE = 1.5


def _as_image(image):
    """Return a PIL Image from either a PIL Image or a filesystem path."""
    from PIL import Image

    if isinstance(image, (str, Path)):
        # Load fully and close the file handle (PIL opens lazily otherwise).
        with Image.open(image) as im:
            return im.copy()
    return image


def extract_text(image, lang: str = "auto") -> str:
    """Run OCR on ``image`` (a PIL Image or path) and return the text.

    ``lang`` is one of the keys in :data:`LANGUAGES` (``"english"``,
    ``"spanish"``, or ``"auto"``).
    """
    if pytesseract is None:
        raise RuntimeError(
            "pytesseract is not installed.\n"
            "Install it with:  python3 -m pip install pytesseract"
        )
    if lang not in LANGUAGES:
        raise ValueError(f"Unknown language: {lang!r} (choose from {LANG_NAMES})")
    img = _as_image(image)
    return pytesseract.image_to_string(img, lang=LANGUAGES[lang])


def tesseract_available() -> bool:
    """Return True if the Tesseract binary can be found and run."""
    if pytesseract is None:
        return False
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


# --------------------------------------------------------------------- PDF

def pdf_available() -> bool:
    """Return True if pypdfium2 is installed (i.e. PDFs can be read)."""
    return pdfium is not None


def _require_pdfium():
    if pdfium is None:
        raise RuntimeError(
            "pypdfium2 is not installed, so PDFs can't be read.\n"
            "Install it with:  python3 -m pip install pypdfium2"
        )


def pdf_page_count(pdf_path) -> int:
    """Return the number of pages in a PDF."""
    _require_pdfium()
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        return len(doc)
    finally:
        doc.close()


def render_pdf_page(pdf_path, page_index, scale=PDF_RENDER_SCALE):
    """Render one page of a PDF to a PIL Image."""
    _require_pdfium()
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        return doc[page_index].render(scale=scale).to_pil()
    finally:
        doc.close()


def extract_text_pdf(pdf_path, lang: str = "auto", scale=PDF_RENDER_SCALE) -> str:
    """OCR every page of a PDF and return the concatenated text.

    Pages are separated by a "--- Page N ---" marker. Renders and OCRs one page
    at a time so memory stays bounded even for large documents.
    """
    _require_pdfium()
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        parts = []
        for i in range(len(doc)):
            img = doc[i].render(scale=scale).to_pil()
            text = extract_text(img, lang=lang).strip()
            parts.append(f"--- Page {i + 1} ---\n{text}")
        return "\n\n".join(parts)
    finally:
        doc.close()
