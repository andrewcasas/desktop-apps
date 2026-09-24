"""Handwriting recognition via TrOCR (optional, heavy dependency).

TrOCR needs PyTorch + HuggingFace ``transformers``, which are large installs and
slow on CPU. This module is kept separate from :mod:`ocr_core` so the rest of
the app stays lightweight — nothing is imported from torch/transformers until
the model is actually loaded, and :func:`handwriting_available` reports whether
the dependencies are present.

The model is loaded lazily on first use and cached in-process. The first call
downloads it from Hugging Face, which can take a while.
"""

from __future__ import annotations

import threading
from pathlib import Path

# The TrOCR handwriting model. ``trocr-base-handwritten`` is the practical
# CPU-friendly default (~330 MB). For maximum accuracy (much slower on CPU)
# switch to ``microsoft/trocr-large-handwritten`` (~1.3 GB).
MODEL_NAME = "microsoft/trocr-base-handwritten"

try:
    import torch  # noqa: F401
    import transformers  # noqa: F401
    _DEPS_AVAILABLE = True
except ImportError:  # pragma: no cover
    _DEPS_AVAILABLE = False

_processor = None
_model = None
_load_error = None
_load_lock = threading.Lock()


def handwriting_available() -> bool:
    """Return True if PyTorch + transformers are installed."""
    return _DEPS_AVAILABLE


def _ensure_loaded():
    global _processor, _model, _load_error
    if _model is not None:
        return
    if _load_error is not None:
        raise RuntimeError(f"Could not load the handwriting model:\n{_load_error}")
    with _load_lock:
        if _model is not None:
            return
        if _load_error is not None:
            raise RuntimeError(f"Could not load the handwriting model:\n{_load_error}")
        try:
            try:
                from transformers import TrOCRProcessor, VisionEncoderDecoderModel
            except ImportError as exc:
                raise RuntimeError(
                    "Can't load TrOCR (the handwriting model) — your version of "
                    "transformers removed TrOCRProcessor.\n"
                    "You're on transformers 5.x; it needs 4.x.\n\n"
                    "Fix it with:\n"
                    '  python3 -m pip install "transformers==4.44.2"\n\n'
                    "Then restart the app."
                ) from exc

            _processor = TrOCRProcessor.from_pretrained(MODEL_NAME)
            _model = VisionEncoderDecoderModel.from_pretrained(MODEL_NAME)
            _model.eval()
        except Exception as exc:
            _load_error = exc
            raise


def extract_handwriting(image, max_new_tokens: int = 128) -> str:
    """Recognise handwritten text in ``image`` (a PIL Image or path) using TrOCR.

    Returns the recognised text. Note: TrOCR's handwriting model is trained on
    English; Spanish accented characters will be unreliable.
    """
    if not _DEPS_AVAILABLE:
        raise RuntimeError(
            "Handwriting recognition needs PyTorch + transformers.\n"
            "Install them with:\n"
            "  python3 -m pip install torch --index-url https://download.pytorch.org/whl/cpu\n"
            "  python3 -m pip install \"transformers==4.44.2\" sentencepiece"
        )
    _ensure_loaded()

    from PIL import Image

    if isinstance(image, (str, Path)):
        img = Image.open(image).convert("RGB")
    else:
        img = image.convert("RGB")

    pixel_values = _processor(images=img, return_tensors="pt").pixel_values
    generated_ids = _model.generate(pixel_values, max_new_tokens=max_new_tokens)
    return _processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
