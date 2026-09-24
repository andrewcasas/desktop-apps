#!/usr/bin/env python3
"""Photo to Text — turn an image or PDF into editable text on Linux Mint.

Open a photo, screenshot, scan, or PDF; Tesseract OCR extracts the text into a
big, editable box; copy it out or save it as a .txt. A "Handwriting" mode uses
TrOCR (optional) for handwritten notes. Dark, low-click, keyboard-friendly.

Usage:
    python3 photo_to_text.py
"""

from __future__ import annotations

import re
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

try:
    from PIL import Image, ImageOps
except ImportError:
    raise SystemExit(
        "Pillow is required.\nInstall it with:\n"
        "  sudo apt install -y python3-pil\n"
        "  (or: python3 -m pip install Pillow)"
    )

try:
    from PIL import ImageTk
except ImportError:
    raise SystemExit(
        "Pillow is installed, but its 'ImageTk' module is missing.\n"
        "On Linux Mint, install it with:\n"
        "  sudo apt install -y python3-pil.imagetk python3-tk"
    )

import ocr_core

# Optional drag-and-drop (the Open button always works even without this).
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    DND_AVAILABLE = True
except Exception:  # pragma: no cover - depends on the environment
    TkinterDnD = None
    DND_FILES = None
    DND_AVAILABLE = False

# --- Dark-mode palette (matches Photo Sorter) ---
BG = "#1e1e1e"
FG = "#e0e0e0"
ACCENT = "#4a9eff"
BTN_BG = "#3a3a3a"
BTN_FG = "#e0e0e0"
BTN_ACTIVE = "#4a4a4a"
BTN_ON = "#2a5d8f"      # "pressed" toggle state
LIST_SEL = "#2a5d8f"    # listbox selection highlight
TEXT_BG = "#252526"
TEXT_FG = "#e0e0e0"

APP_DIR = Path(__file__).resolve().parent
ICON_PATH = APP_DIR / "icon.png"


def _dark_button(parent, text, command, bg=BTN_BG, active=BTN_ACTIVE):
    return tk.Button(
        parent, text=text, command=command, bg=bg, fg=BTN_FG,
        activebackground=active, activeforeground=BTN_FG,
        relief="flat", bd=1, padx=14, pady=4, font=("TkDefaultFont", 11),
    )


def _set_app_icon(root):
    """Give the window the app icon so the task bar shows it, not a gear."""
    try:
        icon = tk.PhotoImage(file=str(ICON_PATH))
        root.iconphoto(True, icon)
        root._app_icon = icon  # keep a reference so it isn't garbage-collected
    except Exception:
        pass  # the icon is cosmetic; never block startup over it


class FileBrowser(tk.Toplevel):
    """A dark, maximised chooser for images and PDFs.

    Mirrors Photo Sorter's ``FolderBrowser`` (which replaced the small,
    light-mode native dialog): dark theme, fills the screen, shows folders
    (accent) plus openable files. Double-click a folder to enter it, or a file
    to open it; select a file and press Enter / click "Open".
    """

    def __init__(self, master, initial_dir=None):
        super().__init__(master)
        self.selected: str | None = None
        self.current = Path(initial_dir) if initial_dir else Path.home()
        self._dirs: list[Path] = []
        self._files: list[Path] = []

        self.configure(bg=BG)
        self.title("Choose an image or PDF")
        self.geometry("900x700")
        self.after(0, lambda: self.attributes("-zoomed", True))

        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.path_var = tk.StringVar()
        tk.Label(self, textvariable=self.path_var, bg=BG, fg=ACCENT,
                 anchor="w", font=("TkDefaultFont", 11)).grid(
            row=0, column=0, sticky="ew", padx=12, pady=(12, 4))

        nav = tk.Frame(self, bg=BG)
        nav.grid(row=1, column=0, sticky="ew", padx=12, pady=4)
        _dark_button(nav, "Up", self.go_up).pack(side="left", padx=(0, 4))
        _dark_button(nav, "Home", self.go_home).pack(side="left", padx=4)
        _dark_button(nav, "Open", self._activate, bg=ACCENT,
                     active="#5aa8ff").pack(side="left", padx=(16, 4))
        _dark_button(nav, "Cancel", self.cancel).pack(side="left", padx=4)

        self.listbox = tk.Listbox(
            self, bg=BG, fg=FG, selectbackground=LIST_SEL,
            selectforeground="#ffffff", highlightthickness=0,
            font=("TkDefaultFont", 12), activestyle="none",
        )
        self.listbox.grid(row=2, column=0, sticky="nsew", padx=12, pady=(4, 4))
        self.listbox.bind("<Double-Button-1>", self._activate)
        self.listbox.bind("<Return>", self._activate)

        tk.Label(self, text="Double-click a folder to open it, or a file to open it. "
                            "Select a file and press Enter (or click 'Open').",
                 bg=BG, fg="#9a9a9a", anchor="w", justify="left",
                 font=("TkDefaultFont", 10)).grid(
            row=3, column=0, sticky="ew", padx=12, pady=(4, 10))

        self._refresh()

    def _refresh(self):
        self.listbox.delete(0, "end")
        self.path_var.set(str(self.current))
        self._dirs = []
        self._files = []
        try:
            entries = sorted(self.current.iterdir(),
                             key=lambda p: (not p.is_dir(), p.name.lower()))
        except (PermissionError, OSError):
            entries = []
        openable = ocr_core.IMAGE_EXTENSIONS | ocr_core.PDF_EXTENSIONS
        for p in entries:
            if p.is_dir() and not p.name.startswith("."):
                self.listbox.insert("end", p.name + "/")
                self.listbox.itemconfig("end", foreground=ACCENT)
                self._dirs.append(p)
            elif (p.is_file() and not p.name.startswith(".")
                  and p.suffix.lower() in openable):
                self.listbox.insert("end", p.name)
                self._files.append(p)

    def _activate(self, _event=None):
        """Enter a selected folder, or open a selected file."""
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self._dirs):
            self.current = self._dirs[idx]
            self._refresh()
            return
        file_idx = idx - len(self._dirs)
        if 0 <= file_idx < len(self._files):
            self.selected = str(self._files[file_idx])
            self.destroy()

    def go_up(self):
        self.current = self.current.parent
        self._refresh()

    def go_home(self):
        self.current = Path.home()
        self._refresh()

    def cancel(self):
        self.selected = None
        self.destroy()


class SaveDialog(tk.Toplevel):
    """A dark, maximised save-as dialog (matches FileBrowser)."""

    def __init__(self, master, initial_dir=None, initial_name="extracted.txt"):
        super().__init__(master)
        self.saved_path: str | None = None
        self.current = Path(initial_dir) if initial_dir else Path.home()
        self._dirs: list[Path] = []
        self._files: list[Path] = []

        self.configure(bg=BG)
        self.title("Save text as .txt")
        self.geometry("900x700")
        self.after(0, lambda: self.attributes("-zoomed", True))

        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.path_var = tk.StringVar()
        tk.Label(self, textvariable=self.path_var, bg=BG, fg=ACCENT,
                 anchor="w", font=("TkDefaultFont", 11)).grid(
            row=0, column=0, sticky="ew", padx=12, pady=(12, 4))

        nav = tk.Frame(self, bg=BG)
        nav.grid(row=1, column=0, sticky="ew", padx=12, pady=4)
        _dark_button(nav, "Up", self.go_up).pack(side="left", padx=(0, 4))
        _dark_button(nav, "Home", self.go_home).pack(side="left", padx=4)
        _dark_button(nav, "Save", self._save, bg=ACCENT,
                     active="#5aa8ff").pack(side="left", padx=(16, 4))
        _dark_button(nav, "Cancel", self.cancel).pack(side="left", padx=4)

        name_frame = tk.Frame(self, bg=BG)
        name_frame.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 4))
        tk.Label(name_frame, text="File name:", bg=BG, fg=FG,
                 font=("TkDefaultFont", 11)).pack(side="left", padx=(0, 8))
        self.name_var = tk.StringVar(value=initial_name)
        self.name_entry = tk.Entry(
            name_frame, textvariable=self.name_var, bg=TEXT_BG, fg=TEXT_FG,
            insertbackground="#ffffff", relief="flat", bd=1,
            font=("TkDefaultFont", 12),
        )
        self.name_entry.pack(side="left", fill="x", expand=True)
        self.name_entry.bind("<Return>", lambda e: self._save())

        self.listbox = tk.Listbox(
            self, bg=BG, fg=FG, selectbackground=LIST_SEL,
            selectforeground="#ffffff", highlightthickness=0,
            font=("TkDefaultFont", 12), activestyle="none",
        )
        self.listbox.grid(row=3, column=0, sticky="nsew", padx=12, pady=(4, 4))
        self.listbox.bind("<Double-Button-1>", self._on_double_click)

        tk.Label(self, text="Double-click a folder to open it. The text is saved "
                            "to the folder above with the file name you typed.",
                 bg=BG, fg="#9a9a9a", anchor="w", justify="left",
                 font=("TkDefaultFont", 10)).grid(
            row=4, column=0, sticky="ew", padx=12, pady=(4, 10))

        self._refresh()
        self.name_entry.focus_set()
        self.name_entry.selection_range(0, "end")

    def _refresh(self):
        self.listbox.delete(0, "end")
        self.path_var.set(f"Save to: {self.current}/")
        self._dirs = []
        self._files = []
        try:
            entries = sorted(self.current.iterdir(),
                             key=lambda p: (not p.is_dir(), p.name.lower()))
        except (PermissionError, OSError):
            entries = []
        for p in entries:
            if p.is_dir() and not p.name.startswith("."):
                self.listbox.insert("end", p.name + "/")
                self.listbox.itemconfig("end", foreground=ACCENT)
                self._dirs.append(p)
            elif p.is_file() and not p.name.startswith("."):
                self.listbox.insert("end", p.name)
                self._files.append(p)

    def _on_double_click(self, _event=None):
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self._dirs):
            self.current = self._dirs[idx]
            self._refresh()
        else:
            file_idx = idx - len(self._dirs)
            if 0 <= file_idx < len(self._files):
                self.name_var.set(self._files[file_idx].name)

    def _save(self):
        name = self.name_var.get().strip()
        if not name:
            return
        if not name.lower().endswith(".txt"):
            name += ".txt"
        target = self.current / name
        if target.exists() and not messagebox.askyesno(
            "Overwrite?", f"{name} already exists.\n\nReplace it?"
        ):
            return
        self.saved_path = str(target)
        self.destroy()

    def go_up(self):
        self.current = self.current.parent
        self._refresh()

    def go_home(self):
        self.current = Path.home()
        self._refresh()

    def cancel(self):
        self.saved_path = None
        self.destroy()


class PhotoToTextApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.image_path = None
        self.pil_image = None        # full-resolution image (image mode only)
        self._pdf_preview_img = None  # cached rendered PDF page (preview scale)
        self._photo = None           # ImageTk preview (kept referenced)
        self.lang = "auto"           # Tesseract language key
        self.mode = "text"           # "text" (Tesseract) or "handwriting" (TrOCR)
        self._busy = False           # guards against re-entry during handwriting
        self.is_pdf = False
        self.pdf_page_count = 0
        self.pdf_page = 0

        self._build_ui()
        self._bind_keys()
        self._set_language("auto")
        self._show_empty()

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        self.root.title("Photo to Text")
        self.root.configure(bg=BG)
        self.root.geometry("1100x800")

        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        # Header: language toggle (left) + handwriting + status (right).
        header = tk.Frame(self.root, bg=BG)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(10, 4))
        header.grid_columnconfigure(6, weight=1)  # spacer pushes status right

        tk.Label(header, text="Language:", bg=BG, fg=FG,
                 font=("TkDefaultFont", 11)).grid(row=0, column=0, sticky="w", padx=(0, 8))

        self.lang_buttons = {}
        for i, name in enumerate(ocr_core.LANG_NAMES):
            b = _dark_button(header, name.title(), lambda n=name: self._set_language(n))
            b.grid(row=0, column=1 + i, padx=2)
            self.lang_buttons[name] = b

        tk.Label(header, text="|", bg=BG, fg="#555555",
                 font=("TkDefaultFont", 12)).grid(row=0, column=4, padx=8)

        self.handwriting_btn = _dark_button(header, "Handwriting", self._set_handwriting)
        self.handwriting_btn.grid(row=0, column=5, padx=2)

        self.status_label = tk.Label(header, text="", bg=BG, fg="#9a9a9a",
                                     anchor="e", font=("TkDefaultFont", 10))
        self.status_label.grid(row=0, column=7, sticky="e", padx=(12, 0))

        # Two panes: image preview (left) + editable text (right).
        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=(12, 6), pady=4)

        text_frame = tk.Frame(self.root, bg=BG)
        text_frame.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=4)
        text_frame.grid_rowconfigure(0, weight=1)
        text_frame.grid_columnconfigure(0, weight=1)

        self.text = tk.Text(
            text_frame, bg=TEXT_BG, fg=TEXT_FG, insertbackground="#ffffff",
            wrap="word", undo=True, relief="flat", bd=1, padx=10, pady=10,
            font=("TkDefaultFont", 12),
        )
        self.text.grid(row=0, column=0, sticky="nsew")
        scroll = tk.Scrollbar(text_frame, command=self.text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=scroll.set)

        # Page navigation (PDFs only — hidden until a PDF is loaded).
        self.page_nav = tk.Frame(self.root, bg=BG)
        self.page_nav.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(4, 0))
        _dark_button(self.page_nav, "\u2039 Prev", self._prev_page).pack(side="left", padx=(0, 6))
        self.page_label = tk.Label(self.page_nav, text="", bg=BG, fg=FG,
                                   font=("TkDefaultFont", 11))
        self.page_label.pack(side="left", padx=6)
        _dark_button(self.page_nav, "Next \u203a", self._next_page).pack(side="left", padx=6)
        self.page_nav.grid_remove()

        # Button bar.
        bar = tk.Frame(self.root, bg=BG)
        bar.grid(row=3, column=0, columnspan=2, sticky="ew", padx=12, pady=(4, 10))
        _dark_button(bar, "Open file", self.open_file, bg=ACCENT,
                     active="#5aa8ff").pack(side="left", padx=(0, 6))
        _dark_button(bar, "Copy", self.copy_all).pack(side="left", padx=6)
        _dark_button(bar, "Save as .txt", self.save_txt).pack(side="left", padx=6)

        self._build_text_menu()

    def _build_text_menu(self):
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Cut", command=lambda: self.text.event_generate("<<Cut>>"))
        menu.add_command(label="Copy", command=lambda: self.text.event_generate("<<Copy>>"))
        menu.add_command(label="Paste", command=lambda: self.text.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Select all", command=lambda: self.text.tag_add("sel", "1.0", "end"))
        self.text.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def _bind_keys(self):
        self.root.bind("<Control-o>", lambda e: self.open_file())
        self.root.bind("<Control-c>", lambda e: self.copy_all())
        self.root.bind("<Control-s>", lambda e: self.save_txt())
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.canvas.bind("<Configure>", lambda e: self._render_preview())
        if DND_AVAILABLE and hasattr(self.root, "drop_target_register"):
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)

    # -------------------------------------------------------------- actions

    def open_file(self):
        # Start in the current file's folder (or home), in a dark maximised browser.
        initial = Path(self.image_path).parent if self.image_path else None
        browser = FileBrowser(self.root, initial_dir=initial)
        self.root.wait_window(browser)
        if browser.selected:
            self.load_file(browser.selected)

    def load_file(self, path):
        path = str(path)
        if Path(path).suffix.lower() in ocr_core.PDF_EXTENSIONS:
            self._load_pdf(path)
        else:
            self._load_image(path)

    def _load_image(self, path):
        try:
            with Image.open(path) as im:
                # Respect EXIF orientation so scans show right-side up.
                self.pil_image = ImageOps.exif_transpose(im).copy()
        except Exception as exc:
            messagebox.showerror("Photo to Text", f"Could not open image:\n{exc}")
            return
        self.is_pdf = False
        self.image_path = path
        self.pdf_page_count = 0
        self._hide_page_nav()
        self._render_preview()
        self._set_status(f"Opened {Path(path).name}")
        self.run_ocr()

    def _load_pdf(self, path):
        try:
            count = ocr_core.pdf_page_count(path)
        except Exception as exc:
            messagebox.showerror("Photo to Text", f"Could not open PDF:\n{exc}")
            return
        if count == 0:
            messagebox.showerror("Photo to Text", "This PDF has no pages.")
            return
        self.is_pdf = True
        self.image_path = path
        self.pil_image = None
        self.pdf_page_count = count
        self.pdf_page = 0
        self._show_page_nav()
        self._render_pdf_page_preview()
        self._render_preview()
        self._set_status(f"Opened {Path(path).name} ({count} pages)")
        self.run_ocr()

    def run_ocr(self):
        if self.image_path is None:
            self._set_status("Open a file first")
            return
        if self.mode == "handwriting":
            self._run_handwriting()
            return
        self._set_status("Extracting text…")
        self.root.update_idletasks()
        try:
            if self.is_pdf:
                text = ocr_core.extract_text_pdf(self.image_path, lang=self.lang)
            else:
                text = ocr_core.extract_text(self.pil_image, lang=self.lang)
        except Exception as exc:
            messagebox.showerror(
                "Photo to Text",
                "Could not extract text.\n\n" + str(exc) +
                "\n\nIf Tesseract or a language pack is missing, run:\n"
                "  sudo apt install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa\n"
                "  python3 -m pip install pytesseract",
            )
            self._set_status("Extraction failed")
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        words = len(text.split())
        name = Path(self.image_path).name
        if self.is_pdf:
            self._set_status(f"{name} · {self.pdf_page_count} pages · {words} words")
        else:
            self._set_status(f"{name} · {words} words")

    # --------------------------------------------------------- mode toggle

    def _set_language(self, name):
        self.mode = "text"
        self.lang = name
        self._update_buttons()
        if self.image_path is not None:
            self.run_ocr()

    def _set_handwriting(self):
        self.mode = "handwriting"
        self._update_buttons()
        if self.image_path is not None:
            self.run_ocr()

    def _update_buttons(self):
        for n, b in self.lang_buttons.items():
            b.configure(bg=(BTN_ON if (self.mode == "text" and n == self.lang) else BTN_BG))
        self.handwriting_btn.configure(bg=(BTN_ON if self.mode == "handwriting" else BTN_BG))

    # ---------------------------------------------------------- handwriting

    def _current_handwriting_image(self):
        if self.is_pdf:
            return ocr_core.render_pdf_page(
                self.image_path, self.pdf_page, scale=ocr_core.PDF_RENDER_SCALE
            )
        return self.pil_image

    def _run_handwriting(self):
        if self._busy:
            return
        import handwriting_core

        if not handwriting_core.handwriting_available():
            messagebox.showinfo(
                "Photo to Text",
                "Handwriting recognition needs PyTorch + transformers.\n\n"
                "Install them with:\n"
                "  python3 -m pip install torch --index-url https://download.pytorch.org/whl/cpu\n"
                "  python3 -m pip install \"transformers==4.44.2\" sentencepiece\n\n"
                "Then restart the app and try again.",
            )
            return
        img = self._current_handwriting_image()
        if img is None:
            self._set_status("No image to recognise")
            return
        captured_path = self.image_path
        self._busy = True
        self._set_status("Recognising handwriting… (first use downloads the model)")

        def worker():
            try:
                text = handwriting_core.extract_handwriting(img)
                error = None
            except Exception as exc:  # noqa: BLE001 - surfaced to the user
                text = None
                error = exc
            self.root.after(0, lambda: self._handwriting_done(captured_path, text, error))

        threading.Thread(target=worker, daemon=True).start()

    def _handwriting_done(self, captured_path, text, error):
        self._busy = False
        if self.image_path != captured_path:
            return  # a different file was loaded meanwhile — discard stale result
        if error is not None:
            messagebox.showerror("Photo to Text", f"Handwriting recognition failed:\n{error}")
            self._set_status("Recognition failed")
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        words = len(text.split())
        self._set_status(f"Handwriting · {words} words")

    # ---------------------------------------------------------- copy / save

    def copy_all(self):
        text = self.text.get("1.0", "end-1c")
        if not text:
            self._set_status("Nothing to copy")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._set_status("Copied to clipboard")

    def save_txt(self):
        initial = Path(self.image_path).parent if self.image_path else None
        dialog = SaveDialog(self.root, initial_dir=initial,
                            initial_name=self._default_txt_name())
        self.root.wait_window(dialog)
        if dialog.saved_path:
            self._write_txt(dialog.saved_path)

    def _default_txt_name(self):
        if self.image_path:
            return Path(self.image_path).stem + ".txt"
        return "extracted.txt"

    def _write_txt(self, path):
        text = self.text.get("1.0", "end-1c")
        Path(path).write_text(text, encoding="utf-8")
        self._set_status(f"Saved {Path(path).name}")

    # --------------------------------------------------------------- preview

    def _preview_source(self):
        return self._pdf_preview_img if self.is_pdf else self.pil_image

    def _render_pdf_page_preview(self):
        """Render the current PDF page to the preview cache (preview scale)."""
        if not self.is_pdf:
            return
        try:
            self._pdf_preview_img = ocr_core.render_pdf_page(
                self.image_path, self.pdf_page, scale=ocr_core.PDF_PREVIEW_SCALE
            )
        except Exception:
            self._pdf_preview_img = None

    def _render_preview(self):
        self.canvas.delete("all")
        img = self._preview_source()
        if img is None:
            return
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 2 or ch < 2:
            return
        # Fit-to-window (never upscales past 100%).
        fit = min(1.0, (cw - 20) / img.width, (ch - 20) / img.height)
        new_w = max(int(img.width * fit), 1)
        new_h = max(int(img.height * fit), 1)
        # Works on modern Pillow (Image.Resampling) and Mint 21's older Pillow
        # (only Image.LANCZOS exists there).
        resized = img.resize(
            (new_w, new_h), getattr(Image, "Resampling", Image).LANCZOS
        )
        self._photo = ImageTk.PhotoImage(resized)
        self.canvas.create_image(cw // 2, ch // 2, image=self._photo, anchor="center")

    def _show_empty(self):
        self.text.delete("1.0", "end")
        self.is_pdf = False
        self.pdf_page_count = 0
        self._hide_page_nav()
        self._render_preview()
        self._set_status("Open an image or drop one here")

    def _set_status(self, message):
        self.status_label.config(text=message)

    # ------------------------------------------------------------ page nav

    def _show_page_nav(self):
        self.page_nav.grid()
        self._update_page_label()

    def _hide_page_nav(self):
        self.page_nav.grid_remove()

    def _update_page_label(self):
        self.page_label.config(text=f"Page {self.pdf_page + 1} of {self.pdf_page_count}")

    def _prev_page(self):
        if self.is_pdf and self.pdf_page > 0:
            self.pdf_page -= 1
            self._render_pdf_page_preview()
            self._render_preview()
            self._update_page_label()

    def _next_page(self):
        if self.is_pdf and self.pdf_page < self.pdf_page_count - 1:
            self.pdf_page += 1
            self._render_pdf_page_preview()
            self._render_preview()
            self._update_page_label()

    # ------------------------------------------------------------ drag-drop

    def _on_drop(self, event):
        try:
            data = event.data
        except AttributeError:
            return
        paths = re.findall(r"\{[^}]*\}|\S+", data)
        if not paths:
            return
        p = paths[0]
        if p.startswith("{") and p.endswith("}"):
            p = p[1:-1]
        self.load_file(p)


def main():
    root_cls = TkinterDnD.Tk if DND_AVAILABLE else tk.Tk
    root = root_cls(className="PhotoToText")
    _set_app_icon(root)
    PhotoToTextApp(root)
    # Maximise (fills the screen but keeps the title bar + resize).
    root.after(0, lambda: root.attributes("-zoomed", True))
    root.mainloop()


if __name__ == "__main__":
    main()
