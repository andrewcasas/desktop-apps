"""Headless tests for Photo Sorter's core logic (no GUI, no display needed)."""

import shutil
import tempfile
import unittest
from pathlib import Path

import sorter_core


class TestCore(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="photosorter_test_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _touch(self, *names):
        for name in names:
            p = self.tmp / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x")

    def test_scan_images_case_insensitive_and_sorted(self):
        self._touch("b.PNG", "a.jpg", "c.JPEG", "note.txt", "sub/inside.jpg")
        self.assertEqual(
            sorter_core.scan_images(self.tmp),
            ["a.jpg", "b.PNG", "c.JPEG", "sub/inside.jpg"],
        )

    def test_scan_images_skips_hidden(self):
        self._touch("a.jpg", ".hidden.jpg", ".DS_Store", "b.png")
        self.assertEqual(sorter_core.scan_images(self.tmp), ["a.jpg", "b.png"])

    def test_scan_is_recursive(self):
        self._touch("top.jpg", "sub/nested.png", "sub/deeper/third.gif")
        self.assertEqual(
            sorter_core.scan_images(self.tmp),
            ["sub/deeper/third.gif", "sub/nested.png", "top.jpg"],
        )

    def test_scan_skips_hidden_dirs(self):
        self._touch("a.jpg", ".trash/x.jpg", "sub/.git/y.jpg", "sub/keep.jpg")
        self.assertEqual(sorter_core.scan_images(self.tmp), ["a.jpg", "sub/keep.jpg"])

    def test_scan_new_formats(self):
        self._touch("a.webp", "b.gif", "c.bmp", "d.tiff", "e.heic", "f.jfif")
        self.assertEqual(
            sorter_core.scan_images(self.tmp),
            ["a.webp", "b.gif", "c.bmp", "d.tiff", "e.heic", "f.jfif"],
        )

    def test_scan_excludes_videos_by_default(self):
        self._touch("a.jpg", "b.mp4", "c.png", "d.mov")
        self.assertEqual(sorter_core.scan_images(self.tmp), ["a.jpg", "c.png"])

    def test_scan_includes_videos_when_asked(self):
        self._touch("a.jpg", "b.mp4", "c.png", "d.mov")
        self.assertEqual(
            sorter_core.scan_images(self.tmp, include_videos=True),
            ["a.jpg", "b.mp4", "c.png", "d.mov"],
        )

    def test_detect_subfolders(self):
        self._touch("a.jpg", "spanish/x", "medical/y", "misc/z")
        self.assertEqual(sorter_core.detect_subfolders(self.tmp),
                         ["medical", "misc", "spanish"])

    def test_detect_subfolders_skips_hidden(self):
        self._touch("a.jpg", ".trash/x", "spanish/y", ".git/z")
        self.assertEqual(sorter_core.detect_subfolders(self.tmp), ["spanish"])

    def test_build_keymap_unique_first_letters(self):
        keymap, conflicts = sorter_core.build_keymap(["spanish", "medical", "recipes"])
        self.assertEqual(keymap, {"s": "spanish", "m": "medical", "r": "recipes"})
        self.assertEqual(conflicts, [])

    def test_build_keymap_conflict(self):
        keymap, conflicts = sorter_core.build_keymap(["medical", "misc"])
        self.assertEqual(keymap, {"m": "medical"})  # alphabetically first wins
        self.assertEqual(conflicts, [("m", "medical", "misc")])

    def test_build_keymap_skips_non_alnum(self):
        keymap, _ = sorter_core.build_keymap(["-archive", "_temp", "2024"])
        self.assertNotIn("-", keymap)
        self.assertNotIn("_", keymap)
        self.assertIn("2", keymap)
        self.assertEqual(keymap["2"], "2024")

    def test_move_file(self):
        self._touch("a.jpg")
        dst_folder = self.tmp / "spanish"
        dst_folder.mkdir()
        moved = sorter_core.move_file(self.tmp / "a.jpg", dst_folder)
        self.assertEqual(Path(moved), dst_folder / "a.jpg")
        self.assertFalse((self.tmp / "a.jpg").exists())
        self.assertTrue((dst_folder / "a.jpg").exists())

    def test_move_file_collision_gets_suffix(self):
        self._touch("a.jpg")
        dst_folder = self.tmp / "spanish"
        dst_folder.mkdir()
        (dst_folder / "a.jpg").write_bytes(b"already here")
        moved = sorter_core.move_file(self.tmp / "a.jpg", dst_folder)
        self.assertEqual(Path(moved), dst_folder / "a_1.jpg")

    def test_move_file_nested_source(self):
        self._touch("sub/a.jpg")
        dst_folder = self.tmp / "spanish"
        dst_folder.mkdir()
        moved = sorter_core.move_file(self.tmp / "sub" / "a.jpg", dst_folder)
        self.assertEqual(Path(moved), dst_folder / "a.jpg")
        self.assertFalse((self.tmp / "sub" / "a.jpg").exists())
        self.assertTrue((dst_folder / "a.jpg").exists())

    def test_undo_roundtrip(self):
        self._touch("a.jpg")
        dst_folder = self.tmp / "spanish"
        dst_folder.mkdir()
        moved = sorter_core.move_file(self.tmp / "a.jpg", dst_folder)
        sorter_core.move_file_back(moved, self.tmp / "a.jpg")
        self.assertTrue((self.tmp / "a.jpg").exists())
        self.assertFalse((dst_folder / "a.jpg").exists())

    def test_rename_file_in_place(self):
        self._touch("a.jpg")
        new = sorter_core.rename_file(self.tmp / "a.jpg", "renamed.jpg")
        self.assertEqual(Path(new), self.tmp / "renamed.jpg")
        self.assertTrue((self.tmp / "renamed.jpg").exists())
        self.assertFalse((self.tmp / "a.jpg").exists())

    def test_rename_file_same_name_is_noop(self):
        self._touch("a.jpg")
        new = sorter_core.rename_file(self.tmp / "a.jpg", "a.jpg")
        self.assertEqual(Path(new), self.tmp / "a.jpg")
        self.assertTrue((self.tmp / "a.jpg").exists())

    def test_rename_file_refuses_existing(self):
        self._touch("a.jpg", "b.jpg")
        with self.assertRaises(FileExistsError):
            sorter_core.rename_file(self.tmp / "a.jpg", "b.jpg")
        self.assertTrue((self.tmp / "a.jpg").exists())
        self.assertTrue((self.tmp / "b.jpg").exists())

    def test_rename_file_rejects_empty(self):
        self._touch("a.jpg")
        with self.assertRaises(ValueError):
            sorter_core.rename_file(self.tmp / "a.jpg", "   ")

    def test_rename_file_rejects_path_separator(self):
        self._touch("a.jpg")
        with self.assertRaises(ValueError):
            sorter_core.rename_file(self.tmp / "a.jpg", "sub/b.jpg")


if __name__ == "__main__":
    unittest.main(verbosity=2)
