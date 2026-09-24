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
        self.assertEqual(sorter_core.scan_images(self.tmp), ["a.jpg", "b.PNG", "c.JPEG"])

    def test_scan_images_skips_hidden(self):
        self._touch("a.jpg", ".hidden.jpg", ".DS_Store", "b.png")
        self.assertEqual(sorter_core.scan_images(self.tmp), ["a.jpg", "b.png"])

    def test_scan_is_non_recursive(self):
        self._touch("top.jpg", "sub/nested.png")
        self.assertEqual(sorter_core.scan_images(self.tmp), ["top.jpg"])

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

    def test_undo_roundtrip(self):
        self._touch("a.jpg")
        dst_folder = self.tmp / "spanish"
        dst_folder.mkdir()
        moved = sorter_core.move_file(self.tmp / "a.jpg", dst_folder)
        sorter_core.move_file_back(moved, self.tmp / "a.jpg")
        self.assertTrue((self.tmp / "a.jpg").exists())
        self.assertFalse((dst_folder / "a.jpg").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
