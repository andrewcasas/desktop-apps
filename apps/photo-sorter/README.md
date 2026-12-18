# Photo Sorter

A lightweight Linux desktop app that lets you sort photos and videos into
subfolders with **one keypress each** — built to minimise hand and wrist strain.

Point it at a folder, tap the arrow keys to look through your photos, and press
the first letter of a subfolder's name to file the current photo there. Press
`u` to undo the last move. Photos inside subfolders are found automatically.

## Features

* **Dark mode** throughout
* **Recursive scanning** — finds photos (and videos) inside subfolders at any
  depth, not just the top level
* **Portrait photos show upright** (EXIF orientation respected)
* **Videos** (`.mp4`, `.mov`, …) are included and sortable — shown as a
  filename placeholder (no video preview)
* **Back button** (lower-left) — return to the folder browser to pick a
  different folder
* **Opens maximised** — fills the screen, but keeps a normal title bar
  (minimise / close) and stays resizable
* **Built-in folder browser** — shows your photo files (not just folders)
* **Delete** button and key (moves to a hidden `.trash` folder — recoverable)
* **Rename** — rename the current photo/video in place (button or `F2`); the
  extension is kept automatically
* **Copy name** — copy the current file's name to the clipboard (button or
  `Ctrl+C`)
* **Wrap-around navigation** — arrows loop from last to first and back
* One-key sorting, single-key undo
* **Zoom & pan** — mouse-wheel to zoom, drag to pan around a zoomed photo

## Requirements

* Linux (built for Linux Mint, but any desktop with Python + Tk works)
* Python 3.8+
* Pillow (image loading + EXIF orientation handling)
* *(optional)* `pillow-heif` — only needed to display HEIC/HEIF photos

## Install

```bash
# 1. Get the code (if you haven't already cloned it) — Photo Sorter lives in
#    the desktop-apps repo, under apps/photo-sorter/
git clone git@github.com:andrewcasas/desktop-apps.git
cd desktop-apps/apps/photo-sorter

# 2. Install the three packages it needs (do this once)
sudo apt install -y python3-pil python3-pil.imagetk python3-tk
```

Those three are:

| Package | What it provides |
|---|---|
| `python3-pil` | Pillow — opens/resizes images, reads EXIF orientation |
| `python3-pil.imagetk` | The bridge that shows images in the window |
| `python3-tk` | The window toolkit itself (Tk) |

> If apt's packages are unavailable, fall back to pip:
> `python3 -m pip install --user Pillow`
> (add `--break-system-packages` if pip complains on Mint 22)

### HEIC / HEIF photos (optional)

Modern phones sometimes save photos as `.heic`. To display those, install the
one extra package:

```bash
python3 -m pip install --user pillow-heif
```

Without it, `.heic` files are still *listed* but show as "Could not open".
(JPG/PNG and the other built-in formats don't need this.)

## Run

```bash
python3 photo_sorter.py
```

## Desktop shortcut (optional but nice)

Run this once from inside the app folder to put a clickable icon on your
desktop:

```bash
./install-desktop-shortcut.sh
```

If the icon shows as a generic file, right-click it → **Allow Launching**.

## How to use

1. A dark, full-size folder browser opens. Navigate to the folder that holds
   your photos (double-click a folder to open it), then click
   **"Select this folder"**.
2. The app shows the photos one at a time in alphabetical (≈ date) order,
   including any inside subfolders.
3. Subfolders of your source folder become sorting targets automatically.

| Key | Action |
|-----|--------|
| `→` / `←` | Next / previous photo (wraps around at the ends) |
| First letter/number of a subfolder | Move the photo there, then advance |
| `Delete` | Move the photo to the hidden `.trash` folder |
| `u` | Undo the last move or delete |
| `F2` | Rename the current photo/video |
| `Ctrl+C` | Copy the current file's name to the clipboard |
| Mouse wheel | Zoom in / out |
| Drag | Pan around a zoomed photo |
| `+` / `−` | Zoom in / out |
| `0` | Reset zoom to fit |
| `Esc` | Close |

Notes:

* **Back** — the lower-left **Back** button returns you to the folder browser
  so you can pick a different folder without restarting.
* **Delete is recoverable** — deleted photos go into a hidden `.trash` folder
  inside the source folder (not gone forever). Undo (`u`) brings the last one
  back, or you can empty `.trash` yourself to free space.
* **Folder naming tip:** name your subfolders so each starts with a *different*
  letter or number — e.g. `spanish`, `medical`, `misc` work great. If two folders
  share a first letter, only one gets the shortcut and the app warns you.
* **Rename & Copy name** — buttons in the lower bar (or `F2` / `Ctrl+C`).
  Rename opens a small dialog with the current name filled in; type the new
  name and press Enter. The extension is kept unless you change it. Copy name
  puts the filename (not the full path) on your clipboard.

## What it does *not* do

* Edit or rotate photos (it *does* auto-orient them for display, and can rename the file in place)
* Preview videos (they're shown as a filename placeholder — still sortable/deletable)
* Multi-level undo (single-level only)

## Project layout

```
photo_sorter.py              # the Tkinter app
sorter_core.py               # sorting logic (no GUI deps) — unit-testable
test_core.py                 # headless tests for the core logic
smoke_test.py                # optional GUI smoke test (needs a display)
install-desktop-shortcut.sh  # puts a shortcut + icon on your desktop
make_icon.py                 # regenerates icon.png
icon.png                     # app/desktop icon
requirements.txt
run.sh
```
