"""GUI smoke test — runs the real Tkinter app under a virtual display."""

import shutil
import tempfile
import tkinter as tk
from pathlib import Path

from PIL import Image

import photo_sorter

tmp = Path(tempfile.mkdtemp(prefix="photosorter_smoke_"))
try:
    # Three basic test images, distinct sizes/colours.
    for i, name in enumerate(["a.jpg", "b.png", "c.jpg"]):
        Image.new("RGB", (200, 100 + i * 20), (i * 80, 100, 150)).save(tmp / name)

    # A portrait phone photo: stored landscape (200x100) with EXIF orientation 6,
    # so it should be auto-rotated to 100x200 when displayed.
    portrait = Image.new("RGB", (200, 100), (200, 50, 50))
    exif = portrait.getexif()
    exif[0x0112] = 6  # Orientation
    portrait.save(tmp / "portrait.jpg", exif=exif)

    # Subfolders + a hidden trash folder + a stray non-image file.
    (tmp / "spanish").mkdir()
    (tmp / "medical").mkdir()
    (tmp / ".trash").mkdir()
    (tmp / "notes.txt").write_text("ignore me")
    (tmp / ".hidden.jpg").write_bytes(b"hidden image")

    root = tk.Tk()

    # --- FolderBrowser: shows folders + image/video files, hides hidden/non-media ---
    fb = photo_sorter.FolderBrowser(root, initial_dir=str(tmp))
    fb.update()
    items = list(fb.listbox.get(0, "end"))
    print("browser items:", items)
    assert "spanish/" in items and "medical/" in items, items
    assert "a.jpg" in items and "portrait.jpg" in items, items
    assert ".trash/" not in items, "hidden .trash should be excluded"
    assert "notes.txt" not in items, "non-image files should be excluded"
    assert ".hidden.jpg" not in items, "hidden files should be excluded"
    fb.select()
    assert fb.selected == str(tmp), fb.selected
    print("FolderBrowser: OK")

    # --- PhotoSorterApp (top-level images) ---
    root.geometry("900x700")
    app = photo_sorter.PhotoSorterApp(root, str(tmp))
    root.update()

    print("images:", app.images)
    print("keymap:", app.keymap)
    print("canvas size:", app.canvas.winfo_width(), "x", app.canvas.winfo_height())
    print("photo rendered:", app._photo is not None)
    assert app._photo is not None, "image did not render"
    assert app.images == ["a.jpg", "b.png", "c.jpg", "portrait.jpg"], app.images
    assert app.keymap == {"m": "medical", "s": "spanish"}, app.keymap

    # Circular navigation + EXIF orientation.
    app.index = 0
    app.step(-1)
    assert app.images[app.index] == "portrait.jpg", app.images[app.index]
    assert app._orig.size == (100, 200), app._orig.size
    app.step(1)
    assert app.images[app.index] == "a.jpg", app.images[app.index]
    print("circular nav + EXIF orientation: OK")

    # Zoom in, then reset.
    w0 = app._photo.width()
    app._zoom(2.0)
    assert app._photo.width() > w0, (w0, app._photo.width())
    app._reset_zoom()
    assert app._photo.width() == w0, (w0, app._photo.width())
    print("zoom: OK")

    # Move b.png to 'spanish'.
    app.index = 1
    app._show_current()
    app._move_to("spanish")
    assert app.images == ["a.jpg", "c.jpg", "portrait.jpg"], app.images
    assert sorted(p.name for p in (tmp / "spanish").iterdir()) == ["b.png"]

    # Undo the move.
    app.undo()
    assert app.images == ["a.jpg", "b.png", "c.jpg", "portrait.jpg"], app.images
    assert app.images[app.index] == "b.png"
    assert list((tmp / "spanish").iterdir()) == []
    print("move + undo: OK")

    # Delete a.jpg -> goes to .trash; undo restores it.
    app.index = 0
    app._show_current()
    app._delete_current()
    assert app.images == ["b.png", "c.jpg", "portrait.jpg"], app.images
    assert sorted(p.name for p in (tmp / ".trash").iterdir()) == ["a.jpg"]
    app.undo()
    assert app.images == ["a.jpg", "b.png", "c.jpg", "portrait.jpg"], app.images
    assert list((tmp / ".trash").iterdir()) == []
    print("delete + undo: OK")

    # Rename b.png -> renamed_b.png (in place; list re-sorts, view follows).
    app.index = app.images.index("b.png")
    app._show_current()
    app._do_rename("renamed_b.png")
    assert "b.png" not in app.images, app.images
    assert "renamed_b.png" in app.images, app.images
    assert (tmp / "renamed_b.png").exists(), "renamed file missing"
    assert not (tmp / "b.png").exists(), "old file still present"
    assert app.images[app.index] == "renamed_b.png", app.images[app.index]
    print("rename: OK")

    # Copy name -> clipboard holds the filename.
    app._copy_name()
    root.update()
    assert root.clipboard_get() == "renamed_b.png", root.clipboard_get()
    print("copy name: OK")

    # --- Back button: tears down the sorter and fires on_back ---
    back_called = []
    app.on_back = lambda: back_called.append(True)
    app._go_back()
    assert back_called == [True], back_called
    assert not app.container.winfo_exists(), "container should be destroyed"
    print("back button: OK")

    root.destroy()

    # --- Recursive scan + videos (fresh root + folder) ---
    tmp2 = Path(tempfile.mkdtemp(prefix="photosorter_smoke2_"))
    (tmp2 / "trip" / "landers").mkdir(parents=True)
    Image.new("RGB", (60, 60), (0, 0, 255)).save(tmp2 / "trip" / "landers" / "deep.jpg")
    Image.new("RGB", (60, 60), (0, 255, 0)).save(tmp2 / "trip" / "top.jpg")
    (tmp2 / "trip" / "clip.mp4").write_bytes(b"fake video")

    root2 = tk.Tk()
    root2.geometry("800x600")
    app2 = photo_sorter.PhotoSorterApp(root2, str(tmp2 / "trip"))
    root2.update()
    print("recursive images:", app2.images)
    assert app2.images == ["clip.mp4", "landers/deep.jpg", "top.jpg"], app2.images

    # Video -> placeholder, no crash, no image object.
    app2.index = app2.images.index("clip.mp4")
    app2._show_current()
    assert app2._photo is None and app2._orig is None, "video should have no image"

    # Nested image -> actually renders.
    app2.index = app2.images.index("landers/deep.jpg")
    app2._show_current()
    assert app2._photo is not None, "nested image did not render"
    print("recursive scan + videos: OK")

    root2.destroy()
    shutil.rmtree(tmp2, ignore_errors=True)

    print("SMOKE TEST PASSED")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
