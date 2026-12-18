"""Core logic for Photo Sorter (no GUI dependencies).

Kept separate from the Tkinter UI so the sorting logic can be
unit-tested headlessly and reused. Pure stdlib.
"""

from __future__ import annotations

import shutil
from pathlib import Path

# Image formats we handle (matched case-insensitively).
IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png",
    ".webp", ".gif", ".bmp", ".tif", ".tiff", ".jfif",
    ".heic", ".heif",
}

# Video formats we can sort (no preview — shown as a placeholder, never opened).
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}

# Everything the app considers "sortable" (images + videos).
SCAN_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS


def scan_images(folder, include_videos=False) -> list[str]:
    """Return sorted relative paths of images under ``folder``, recursively.

    Looks inside subfolders at any depth. Hidden files and folders (names
    starting with ``.``), such as the app's own ``.trash`` folder, are skipped.
    Paths are relative to ``folder`` with POSIX separators, so the GUI can
    re-join them with ``folder / relpath``.

    With ``include_videos=True``, video files are included too.
    """
    folder = Path(folder)
    exts = SCAN_EXTENSIONS if include_videos else IMAGE_EXTENSIONS
    results = []
    for entry in folder.rglob("*"):
        rel = entry.relative_to(folder)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if entry.is_file() and entry.suffix.lower() in exts:
            results.append(rel.as_posix())
    return sorted(results, key=str.lower)


def detect_subfolders(folder) -> list[str]:
    """Return the alphabetically-sorted names of visible subfolders in `folder`.

    Hidden folders (names starting with "."), such as the app's own ``.trash``
    folder, are excluded so they never become sorting targets.
    """
    folder = Path(folder)
    return sorted(
        entry.name
        for entry in folder.iterdir()
        if entry.is_dir() and not entry.name.startswith(".")
    )


def build_keymap(subfolders: list[str]) -> tuple[dict[str, str], list[tuple]]:
    """Map a single keypress to a destination subfolder.

    Uses the first character (letter or digit) of each subfolder name,
    lowercased. Returns ``(keymap, conflicts)`` where:

    * ``keymap``    = ``{char: folder_name}`` for all non-conflicting folders
    * ``conflicts`` = list of ``(char, winner, loser)`` for folders that
      collide on the same first character (the alphabetically-earlier name wins).
    """
    keymap: dict[str, str] = {}
    conflicts: list[tuple] = []
    for name in subfolders:
        if not name:
            continue
        key = name[0].lower()
        if not key.isalnum():
            continue
        if key in keymap:
            conflicts.append((key, keymap[key], name))
        else:
            keymap[key] = name
    return keymap, conflicts


def unique_destination(path) -> Path:
    """Return ``path``, or a sibling with ``_1``/``_2``/... appended if it exists."""
    path = Path(path)
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    for i in range(1, 10000):
        candidate = path.with_name(f"{stem}_{i}{suffix}")
        if not candidate.exists():
            return candidate
    raise FileExistsError(f"Could not find a free name for {path}")


def move_file(src, dst_folder) -> str:
    """Move ``src`` into ``dst_folder``, avoiding filename collisions.

    Returns the actual destination path the file ended up at (as a string),
    which may differ from ``src.name`` if a same-named file already existed.
    """
    src = Path(src)
    dst_folder = Path(dst_folder)
    dst = unique_destination(dst_folder / src.name)
    shutil.move(str(src), str(dst))
    return str(dst)


def move_file_back(dst, src) -> None:
    """Move ``dst`` back to ``src`` (used by undo)."""
    shutil.move(str(dst), str(src))


def rename_file(src, new_name) -> str:
    """Rename ``src`` to ``new_name`` in place (same folder).

    ``new_name`` is the full new filename including its extension. Raises
    ValueError for an empty name or one containing a path separator, and
    FileExistsError if a different file already uses that name. Returns the
    new path as a string.
    """
    src = Path(src)
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("name cannot be empty")
    if "/" in new_name or "\\" in new_name:
        raise ValueError("name cannot contain path separators")
    dst = src.with_name(new_name)
    if dst == src:
        return str(src)
    if dst.exists():
        raise FileExistsError(f"A file named '{new_name}' already exists")
    src.rename(dst)
    return str(dst)
