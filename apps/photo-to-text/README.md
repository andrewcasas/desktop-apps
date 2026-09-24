# Photo to Text

Turn an image — a photo, screenshot, or scan — or a PDF into editable, copyable
text. A lightweight Linux desktop app built for Linux Mint with a dark,
low-click, keyboard-friendly interface.

Open a file (or drag-and-drop it in), and Tesseract OCR extracts the text into
a big editable box. One click copies it out or saves it as a `.txt`. An optional
**Handwriting** mode uses TrOCR for handwritten notes.

## Features

* **Dark mode** throughout, with large buttons and keyboard shortcuts
* **Open image or PDF**, or **drag-and-drop** a file onto the window
* **Multi-page PDFs** — flip through pages, extract the whole document
* **Auto-extract** — text appears as soon as the file opens
* **Big editable text box** — fix any OCR slips before you copy or save
* **One-click Copy** and **Save as .txt**
* **Language toggle:** English / Spanish / Auto (reads both at once)
* **Handwriting mode** (optional) — recognises handwritten notes via TrOCR
* **EXIF-aware** — phone photos and scans show right-side up
* **Opens maximised** — fills the screen but keeps the title bar and stays resizable

## Requirements

* Linux (built for Linux Mint; any desktop with Python + Tk works)
* Python 3.8+
* **Tesseract OCR** with the English and Spanish language packs
* Python packages: `Pillow`, `pytesseract`, `pypdfium2` (PDF rendering)

## Install

```bash
# 1. Get the code
git clone https://github.com/andrewcasas/photo-to-text.git
cd photo-to-text

# 2. Tesseract + language packs (English + Spanish)
sudo apt install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa

# 3. Pillow (image handling) — three packages on Mint
sudo apt install -y python3-pil python3-pil.imagetk python3-tk

# 4. The Python packages
python3 -m pip install pytesseract pypdfium2
#   (on Mint 22, add --break-system-packages if pip complains)
```

### Handwriting mode (optional — large install)

> ⚠️ **Experimental — not working well yet.** Handwriting recognition currently
> produces unreliable results (slow and often wrong) and is **pending
> troubleshooting**. **Printed text (Tesseract) is the dependable path** — treat
> Handwriting as a work-in-progress for now.

Handwriting recognition uses **TrOCR** (PyTorch). It's ~500 MB of packages plus
a ~330 MB model downloaded on first use, so it's kept optional:

```bash
# CPU-only PyTorch (much smaller than the default, which bundles CUDA)
python3 -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python3 -m pip install "transformers==4.44.2" sentencepiece
#   (transformers must stay on 4.x — v5 removed TrOCR's TrOCRProcessor)
```

> **Optional — drag-and-drop:** the Open button always works, but to drag a file
> onto the window you also need:
> `python3 -m pip install tkinterdnd2`

## Run

```bash
python3 photo_to_text.py
# or
./run.sh
```

## Desktop shortcut (optional but nice)

```bash
./install-desktop-shortcut.sh
```

If the icon shows as a generic file, right-click it → **Allow Launching**.

## How to use

1. Click **Open file** (or drop an image/PDF onto the window).
2. The text appears automatically in the box on the right.
   - For a PDF, use **‹ Prev / Next ›** to flip pages; the box holds the whole
     document with `--- Page N ---` markers.
3. Pick a language (English / Spanish / Auto) to re-extract with a different
   language pack — or click **Handwriting** for handwritten notes.
4. Fix any slips in the text box, then **Copy** or **Save as .txt**.

| Key | Action |
|-----|--------|
| `Ctrl+O` | Open file |
| `Ctrl+C` | Copy all text to the clipboard |
| `Ctrl+S` | Save as .txt |
| `Esc` | Close |
| Right-click in the text box | Cut / Copy / Paste / Select all |

## Notes

* **"Auto"** runs English and Spanish together (`eng+spa`) — Tesseract reads
  both at once, which is the closest thing to auto-detection without a separate
  language model.
* **Handwriting** (TrOCR) is **English-focused** — Spanish accented characters
  (á, é, í, ó, ú, ñ, ü) will be unreliable. It's also **slow on CPU** (~15–20s
  per note); recognition runs in the background so the window stays responsive.
  The model downloads on first use (~330 MB). Quality varies with how clear the
  handwriting is — cleaner is better.

## What it does *not* do (current)

* Auto-saving or batch processing
* Reliable Spanish accents in handwriting
* Reliable handwriting recognition (experimental — poor results, troubleshooting pending)

## Development

```bash
# unit tests (headless)
python3 test_core.py
python3 test_handwriting_core.py   # mocked — no torch needed

# GUI smoke test (needs a virtual display)
sudo apt install -y xvfb        # once
xvfb-run -a python3 smoke_test.py
```

`test_core.py` uses `pypdf` (test-only) to generate multi-page PDF fixtures:
`python3 -m pip install pypdf`.

## Troubleshooting

If extracting text fails with an install error, it's almost always a missing
package — install the one named in the message:

| Error | Fix |
|-------|-----|
| "pytesseract is not installed" | `python3 -m pip install pytesseract` |
| "tesseract is not installed / not in your PATH" | `sudo apt install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa` |
| "Could not open PDF" / pypdfium2 missing | `python3 -m pip install pypdfium2` |
| "Pillow is required" / "No module named PIL" | `sudo apt install -y python3-pil python3-pil.imagetk python3-tk` |
| "cannot import name 'TrOCRProcessor'" (handwriting) | `python3 -m pip install "transformers==4.44.2"` — you have transformers 5.x, which removed it |

> On Mint 22, add `--break-system-packages` to any `pip install` command.

## Project layout

```
photo_to_text.py            # the Tkinter app
ocr_core.py                 # Tesseract + PDF OCR logic (no GUI deps)
handwriting_core.py         # TrOCR handwriting recognition (optional, lazy-loaded)
test_core.py                # headless tests for the OCR core
test_handwriting_core.py    # headless tests for handwriting (mocked)
smoke_test.py               # GUI smoke test (needs a display: xvfb-run)
install-desktop-shortcut.sh # puts a shortcut + icon on your desktop
make_icon.py                # regenerates icon.png
icon.png                    # app/desktop icon
requirements.txt
run.sh
```
