"""GUI smoke test — runs the real Tkinter app under a virtual display.

Run with:  xvfb-run -a python3 smoke_test.py
"""

import shutil
import tempfile
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw

import ocr_core
import photo_to_text


class _StubPytesseract:
    """Deterministic stand-in so the test never depends on real Tesseract."""

    def image_to_string(self, image, lang=None):
        return f"MOCKED OCR TEXT lang={lang}"


_orig_pytesseract = ocr_core.pytesseract
ocr_core.pytesseract = _StubPytesseract()

tmp = Path(tempfile.mkdtemp(prefix="phototext_smoke_"))
try:
    # A test image with text drawn on it.
    img = Image.new("RGB", (400, 220), (30, 30, 30))
    d = ImageDraw.Draw(img)
    d.text((20, 40), "HOLA MUNDO", fill=(255, 255, 255))
    d.text((20, 90), "HELLO WORLD", fill=(255, 255, 255))
    test_img = tmp / "sample.png"
    img.save(test_img)

    root = tk.Tk()
    root.geometry("1000x700")
    app = photo_to_text.PhotoToTextApp(root)
    root.update()

    # Empty state.
    assert app.pil_image is None
    assert app.text.get("1.0", "end-1c") == ""

    # Mode toggle (no file loaded yet, so no OCR is triggered).
    app._set_handwriting()
    assert app.mode == "handwriting"
    assert app.handwriting_btn.cget("bg") == photo_to_text.BTN_ON
    app._set_language("auto")
    assert app.mode == "text"
    assert app.lang == "auto"

    # --- Image path ---
    app.load_file(str(test_img))
    root.update()
    assert app.is_pdf is False
    assert app.image_path == str(test_img)
    assert app.pil_image is not None
    assert app._photo is not None, "preview did not render"
    assert "MOCKED OCR TEXT" in app.text.get("1.0", "end-1c")

    # Language toggle -> re-runs OCR with the new language code.
    app._set_language("spanish")
    assert app.lang == "spanish"
    assert "lang=spa" in app.text.get("1.0", "end-1c")

    # Copy-all fills the clipboard.
    app.copy_all()
    assert app.root.clipboard_get() == app.text.get("1.0", "end-1c")

    # Save-as-txt writes the file (bypassing the file dialog).
    out = tmp / "out.txt"
    app._write_txt(str(out))
    assert out.exists()
    assert out.read_text(encoding="utf-8") == app.text.get("1.0", "end-1c")

    # --- PDF path (single page) ---
    pdf_path = tmp / "doc.pdf"
    Image.new("RGB", (300, 400), "white").save(pdf_path, "PDF")
    app.load_file(str(pdf_path))
    root.update()
    assert app.is_pdf is True
    assert app.pdf_page_count == 1
    assert "--- Page 1 ---" in app.text.get("1.0", "end-1c")
    assert app._pdf_preview_img is not None
    assert app.page_label.cget("text") == "Page 1 of 1"

    # --- PDF page navigation (multi-page) ---
    try:
        from pypdf import PdfWriter
        w = PdfWriter()
        w.add_blank_page(width=300, height=400)
        w.add_blank_page(width=300, height=400)
        two_pdf = tmp / "two.pdf"
        with open(two_pdf, "wb") as f:
            w.write(f)
        app.load_file(str(two_pdf))
        root.update()
        assert app.pdf_page_count == 2
        assert app.page_label.cget("text") == "Page 1 of 2"
        app._next_page()
        assert app.pdf_page == 1
        assert app.page_label.cget("text") == "Page 2 of 2"
        app._prev_page()
        assert app.pdf_page == 0
    except ImportError:
        pass  # pypdf not installed — skip the multi-page nav check

    # --- FileBrowser (dark custom file picker) ---
    fb_dir = tmp / "browse"
    fb_dir.mkdir()
    (fb_dir / "sub").mkdir()
    Image.new("RGB", (50, 50), "white").save(fb_dir / "pic.png")
    Image.new("RGB", (50, 50), "white").save(fb_dir / "scan.jpg")
    Image.new("RGB", (50, 50), "white").save(fb_dir / "doc.pdf", "PDF")
    (fb_dir / "notes.txt").write_text("ignore")
    (fb_dir / ".hidden.png").write_bytes(b"hidden")

    fb = photo_to_text.FileBrowser(root, initial_dir=str(fb_dir))
    fb.update()
    items = list(fb.listbox.get(0, "end"))
    print("browser items:", items)
    assert "sub/" in items
    assert "pic.png" in items and "scan.jpg" in items and "doc.pdf" in items
    assert "notes.txt" not in items, "non-image files should be excluded"
    assert ".hidden.png" not in items, "hidden files should be excluded"

    # Select a file and activate -> its full path is returned.
    fb.listbox.selection_clear(0, "end")
    fb.listbox.selection_set(items.index("pic.png"))
    fb._activate()
    assert fb.selected == str(fb_dir / "pic.png"), fb.selected

    # Folder navigation: enter 'sub', then go up; cancel clears selection.
    fb2 = photo_to_text.FileBrowser(root, initial_dir=str(fb_dir))
    fb2.update()
    fb2.listbox.selection_set(0)  # 'sub/' is first (folders sort before files)
    fb2._activate()
    assert fb2.current == fb_dir / "sub"
    fb2.go_up()
    assert fb2.current == fb_dir
    fb2.cancel()
    assert fb2.selected is None

    # --- SaveDialog (dark save-as dialog) ---
    sd = photo_to_text.SaveDialog(root, initial_dir=str(tmp), initial_name="note")
    sd.update()
    assert sd.name_var.get() == "note"
    sd.name_var.set("my_notes")
    sd._save()
    assert sd.saved_path == str(tmp / "my_notes.txt"), sd.saved_path  # .txt appended

    sd2 = photo_to_text.SaveDialog(root, initial_dir=str(fb_dir), initial_name="x")
    sd2.update()
    sd2.cancel()
    assert sd2.saved_path is None

    root.destroy()
    print("SMOKE TEST PASSED")
finally:
    ocr_core.pytesseract = _orig_pytesseract
    shutil.rmtree(tmp, ignore_errors=True)
