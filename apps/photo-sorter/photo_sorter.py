#!/usr/bin/env python3
"""Photo Sorter — single-keypress photo sorting for Linux Mint.

Built to minimise hand/wrist strain: every action is one keypress.
Sort photos from a source folder into its subfolders, then undo with ``u``.

Usage:
    python3 photo_sorter.py
"""

from __future__ import annotations

import bisect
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

import sorter_core

# Colours (dark mode throughout)
BG = "#1e1e1e"
FG = "#e0e0e0"
ACCENT = "#4a9eff"
BTN_BG = "#3a3a3a"
BTN_FG = "#e0e0e0"
BTN_ACTIVE = "#4a4a4a"
DANGER_BG = "#d32f2f"
DANGER_ACTIVE = "#e53935"
LIST_SEL = "#2a5d8f"

# Where deleted photos go (recoverable, hidden, undo-able).
TRASH_DIR = ".trash"

# Zoom limits (zoom is a multiplier on the fit-to-window scale).
ZOOM_STEP = 1.25
MIN_ZOOM = 0.05
MAX_ZOOM = 16.0

# Keys reserved by the app itself (never mapped to a subfolder).
RESERVED_KEYS = {"u", "0"}  # 'u' = undo, '0' = reset zoom

# App icon (used for the window/task bar icon).
APP_DIR = Path(__file__).resolve().parent
ICON_PATH = APP_DIR / "icon.png"


def _dark_button(parent, text, command, bg=BTN_BG, active=BTN_ACTIVE):
    return tk.Button(
        parent, text=text, command=command, bg=bg, fg=BTN_FG,
        activebackground=active, activeforeground=BTN_FG,
        relief="flat", bd=1, padx=14, pady=4, font=("TkDefaultFont", 11),
    )


def _set_app_icon(root):
    """Give the window(s) the app icon so the task bar shows it, not a gear."""
    try:
        icon = tk.PhotoImage(file=str(ICON_PATH))
        root.iconphoto(True, icon)
        root._app_icon = icon  # keep a reference so it isn't garbage-collected
    except Exception:
        pass  # the icon is cosmetic; never block startup over it


class FolderBrowser(tk.Toplevel):
    """A dark, large folder chooser that shows folders AND image files."""

    def __init__(self, master, initial_dir=None):
        super().__init__(master)
        self.selected: str | None = None
        self.current = Path(initial_dir) if initial_dir else Path.home()
        self._dirs: list[Path] = []
        self._files: list[Path] = []

        self.configure(bg=BG)
        self.title("Choose a folder of photos")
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
        _dark_button(nav, "Select this folder", self.select, bg=ACCENT,
                     active="#5aa8ff").pack(side="left", padx=(16, 4))
        _dark_button(nav, "Cancel", self.cancel).pack(side="left", padx=4)

        self.listbox = tk.Listbox(
            self, bg=BG, fg=FG, selectbackground=LIST_SEL,
            selectforeground="#ffffff", highlightthickness=0,
            font=("TkDefaultFont", 12), activestyle="none",
        )
        self.listbox.grid(row=2, column=0, sticky="nsew", padx=12, pady=(4, 4))
        self.listbox.bind("<Double-Button-1>", self._open_selected)
        self.listbox.bind("<Return>", self._open_selected)

        tk.Label(self, text="Double-click a folder to open it. "
                            "Choose the folder that holds your photos, then click "
                            "'Select this folder'.",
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
        for p in entries:
            if p.is_dir() and not p.name.startswith("."):
                self.listbox.insert("end", p.name + "/")
                self.listbox.itemconfig("end", foreground=ACCENT)
                self._dirs.append(p)
            elif (p.is_file() and not p.name.startswith(".")
                  and p.suffix.lower() in sorter_core.IMAGE_EXTENSIONS):
                self.listbox.insert("end", p.name)
                self._files.append(p)

    def _open_selected(self, _event=None):
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self._dirs):
            self.current = self._dirs[idx]
            self._refresh()

    def go_up(self):
        self.current = self.current.parent
        self._refresh()

    def go_home(self):
        self.current = Path.home()
        self._refresh()

    def select(self):
        self.selected = str(self.current)
        self.destroy()

    def cancel(self):
        self.selected = None
        self.destroy()


class PhotoSorterApp:
    def __init__(self, root: tk.Tk, folder: str):
        self.root = root
        self.folder = Path(folder)

        self.images = sorter_core.scan_images(self.folder)
        if not self.images:
            messagebox.showinfo(
                "Photo Sorter",
                "No JPG or PNG images found in:\n\n" + str(self.folder),
            )
            self.root.destroy()
            return

        subfolders = sorter_core.detect_subfolders(self.folder)
        keymap, conflicts = sorter_core.build_keymap(subfolders)
        self.keymap = keymap
        self.conflicts = list(conflicts)

        # Pull out any folder keys that collide with the app's reserved keys
        # (e.g. a folder named "usa" would otherwise hijack 'u' = undo).
        self.reserved_conflicts: list[tuple] = []
        for key in list(self.keymap):
            if key in RESERVED_KEYS:
                self.reserved_conflicts.append((key, self.keymap.pop(key)))

        self.index = 0
        self.undo_info: tuple[str, str] | None = None  # (original_path, moved_path)
        self._orig = None
        self._photo = None
        self.zoom = 1.0
        self.offset_x = 0
        self.offset_y = 0

        self._build_ui()
        self._bind_keys()

        self._show_current()

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        self.root.title("Photo Sorter")
        self.root.configure(bg=BG)
        self.root.geometry("1000x800")

        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        self.top_label = tk.Label(self.root, bg=BG, fg=FG, anchor="w",
                                  font=("TkDefaultFont", 12))
        self.top_label.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 4))

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=12, pady=4)

        self.legend_label = tk.Label(self.root, bg=BG, fg=ACCENT, anchor="w",
                                     justify="left", font=("TkDefaultFont", 11))
        self.legend_label.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 2))

        self.button_frame = tk.Frame(self.root, bg=BG)
        self.button_frame.grid(row=3, column=0, sticky="ew", padx=12, pady=(2, 10))
        _dark_button(self.button_frame, "Delete", self._delete_current,
                     bg=DANGER_BG, active=DANGER_ACTIVE).pack(side="left", padx=(0, 6))
        _dark_button(self.button_frame, "Undo", self.undo).pack(side="left", padx=6)

    def _bind_keys(self):
        self.root.bind("<Right>", lambda e: self.step(1))
        self.root.bind("<Left>", lambda e: self.step(-1))
        self.root.bind("u", lambda e: self.undo())
        self.root.bind("U", lambda e: self.undo())
        self.root.bind("<Delete>", lambda e: self._delete_current())
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.root.bind("<Configure>", lambda e: self._render())
        # Zoom (mouse wheel + keys) and pan (drag).
        self.canvas.bind("<Button-4>", lambda e: self._zoom(ZOOM_STEP))
        self.canvas.bind("<Button-5>", lambda e: self._zoom(1.0 / ZOOM_STEP))
        self.root.bind("<plus>", lambda e: self._zoom(ZOOM_STEP))
        self.root.bind("<equal>", lambda e: self._zoom(ZOOM_STEP))
        self.root.bind("<minus>", lambda e: self._zoom(1.0 / ZOOM_STEP))
        self.root.bind("0", lambda e: self._reset_zoom())
        self.canvas.bind("<ButtonPress-1>", self._pan_start)
        self.canvas.bind("<B1-Motion>", self._pan_move)
        for key, folder_name in self.keymap.items():
            handler = self._make_key_handler(key)
            self.root.bind(key, handler)
            self.root.bind(key.upper(), handler)

    def _make_key_handler(self, key: str):
        def handler(event=None):
            self._move_to(self.keymap[key])
        return handler

    # ------------------------------------------------------------ navigation

    def step(self, delta: int):
        if not self.images:
            return
        # Wrap around: left at the first photo goes to the last, and vice versa.
        n = len(self.images)
        self.index = (self.index + delta) % n
        self._show_current()

    def _show_current(self):
        if not self.images:
            self._show_empty()
            return
        path = self.folder / self.images[self.index]
        try:
            with Image.open(path) as im:
                # Respect EXIF orientation so portrait photos show right-side up.
                self._orig = ImageOps.exif_transpose(im).copy()
        except Exception as exc:  # corrupt/unreadable image
            self._orig = None
            self._photo = None
            self.canvas.delete("all")
            self.canvas.create_text(
                self.canvas.winfo_width() // 2,
                self.canvas.winfo_height() // 2,
                text=f"Could not open:\n{path.name}",
                fill=FG, justify="center",
            )
            self._update_top()
            return
        # New image: reset zoom/pan back to "fit".
        self.zoom = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self._render()
        self._update_top()

    def _show_empty(self):
        self._orig = None
        self._photo = None
        self.canvas.delete("all")
        self.canvas.create_text(
            self.canvas.winfo_width() // 2,
            self.canvas.winfo_height() // 2,
            text="All done!\n\n(no photos left in this folder)",
            fill=FG, justify="center", font=("TkDefaultFont", 14),
        )
        self.top_label.config(text="Done — folder sorted")
        self._update_legend()

    def _render(self):
        if self._orig is None:
            return
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 2 or ch < 2:
            return
        img = self._orig
        # Fit-to-window scale (never upscales past 100% for a plain "fit"),
        # then apply the user's zoom multiplier on top.
        fit = min(1.0, (cw - 20) / img.width, (ch - 20) / img.height)
        scale = fit * self.zoom
        # Cap the on-screen size so we never try to allocate a gigantic bitmap.
        max_dim = max(cw, ch) * 4
        scale = min(scale, max_dim / max(img.width, img.height))
        scale = max(scale, 0.02)
        if abs(scale - 1.0) < 1e-6:
            resized = img
        else:
            new_w = max(int(img.width * scale), 1)
            new_h = max(int(img.height * scale), 1)
            # Works on modern Pillow (>=9.1, via Image.Resampling) and the older
            # Pillow that ships with Mint 21 (only Image.LANCZOS exists there).
            resized = img.resize((new_w, new_h), getattr(Image, "Resampling", Image).LANCZOS)
        # Clamp the pan offset so the image can't be dragged off-screen.
        iw, ih = resized.size
        limit_x = max(0, (iw - cw) / 2 + 40)
        limit_y = max(0, (ih - ch) / 2 + 40)
        self.offset_x = max(-limit_x, min(limit_x, self.offset_x))
        self.offset_y = max(-limit_y, min(limit_y, self.offset_y))
        self._photo = ImageTk.PhotoImage(resized)
        self.canvas.delete("all")
        self.canvas.create_image(
            cw // 2 + self.offset_x, ch // 2 + self.offset_y,
            image=self._photo, anchor="center",
        )

    # ------------------------------------------------------------------ zoom

    def _zoom(self, factor: float):
        self.zoom = min(MAX_ZOOM, max(MIN_ZOOM, self.zoom * factor))
        self._render()

    def _reset_zoom(self):
        self.zoom = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self._render()

    def _pan_start(self, event):
        self._pan_x = event.x
        self._pan_y = event.y

    def _pan_move(self, event):
        self.offset_x += event.x - self._pan_x
        self.offset_y += event.y - self._pan_y
        self._pan_x = event.x
        self._pan_y = event.y
        self._render()

    # ---------------------------------------------------------------- sorting

    def _move_to(self, folder_name: str):
        if not self.images:
            return
        filename = self.images[self.index]
        src = self.folder / filename
        dst_folder = self.folder / folder_name
        try:
            dst = sorter_core.move_file(src, dst_folder)
        except Exception as exc:
            messagebox.showerror("Photo Sorter", f"Could not move file:\n{exc}")
            return
        self.undo_info = (str(src), dst)
        # Remove from list; keep index stable (now points at the next image).
        self.images.pop(self.index)
        if self.index >= len(self.images):
            self.index = len(self.images) - 1
        self._show_current()

    def _delete_current(self):
        """Move the current photo into the hidden .trash folder (undo-able)."""
        if not self.images:
            return
        filename = self.images[self.index]
        src = self.folder / filename
        trash = self.folder / TRASH_DIR
        trash.mkdir(exist_ok=True)
        try:
            dst = sorter_core.move_file(src, trash)
        except Exception as exc:
            messagebox.showerror("Photo Sorter", f"Could not delete file:\n{exc}")
            return
        self.undo_info = (str(src), dst)
        self.images.pop(self.index)
        if self.index >= len(self.images):
            self.index = len(self.images) - 1
        self._show_current()

    def undo(self):
        if self.undo_info is None:
            self._flash("Nothing to undo")
            return
        src, dst = self.undo_info
        self.undo_info = None
        try:
            if Path(dst).exists():
                sorter_core.move_file_back(dst, src)
            elif Path(src).exists():
                pass  # already back somehow
        except Exception as exc:
            messagebox.showerror("Photo Sorter", f"Could not undo:\n{exc}")
            return
        # Reinsert the filename at its correct sorted position and jump to it.
        filename = Path(src).name
        bisect.insort(self.images, filename)
        self.index = self.images.index(filename)
        self._show_current()

    # ----------------------------------------------------------------- status

    def _update_top(self):
        if not self.images:
            return
        filename = self.images[self.index]
        self.top_label.config(text=f"{filename}   ({self.index + 1} of {len(self.images)})")
        self._update_legend()

    def _update_legend(self):
        if self.keymap:
            parts = [f"[{k}] → {v}" for k, v in sorted(self.keymap.items())]
            legend = "    ".join(parts)
        else:
            legend = "(no subfolders to sort into)"
        nav = "←/→ navigate    scroll = zoom    drag = pan    [u] undo    [Del] delete    [Esc] close"
        hint = "Zoom keys: + / − / 0 (fit).  Tip: name subfolders so each starts with a different letter/number."
        text = f"{legend}\n{nav}    {hint}"
        if self.conflicts:
            for ch, winner, loser in self.conflicts:
                text += f"\n⚠ '{ch}' conflict: “{loser}” ignored — “{winner}” uses [{ch}]"
        if self.reserved_conflicts:
            for ch, name in self.reserved_conflicts:
                text += f"\n⚠ “{name}” starts with a reserved key [{ch}] — rename it to sort with one key"
        self.legend_label.config(text=text)

    def _flash(self, message: str):
        """Briefly show a message in the top label, then restore it."""
        if not self.images:
            return
        original = self.top_label.cget("text")
        self.top_label.config(text=message)
        self.root.after(1500, lambda: self.top_label.config(text=original))


def main():
    root = tk.Tk(className="PhotoSorter")
    root.withdraw()  # hide the empty main window while we pick a folder
    _set_app_icon(root)
    browser = FolderBrowser(root)
    root.wait_window(browser)  # block until the browser is closed
    folder = browser.selected
    if not folder:
        root.destroy()
        return
    PhotoSorterApp(root, folder)
    root.deiconify()
    # Maximise (fills the screen but keeps the title bar with minimise/close).
    root.after(0, lambda: root.attributes("-zoomed", True))
    root.mainloop()


if __name__ == "__main__":
    main()
