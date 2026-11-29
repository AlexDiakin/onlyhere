import unittest

from onlyhere.matching import check
from onlyhere.report import collapse, human_size, printable

from .helpers import TreeTestCase


class CollapseTest(TreeTestCase):
    def lines(self, source_files, library_files=None):
        source = self.tree("card", source_files)
        result = check(source, [self.tree("lib", library_files or {})])
        return [(label, count) for label, count, _ in collapse(result)]

    def test_a_fully_missing_folder_becomes_one_line(self):
        files = {f"trip/day/{n}": bytes([n]) * n for n in range(1, 5)}
        files["loose"] = b"loose file"

        self.assertEqual(self.lines(files), [("loose", 1), ("trip/", 4)])

    def test_a_partly_copied_folder_lists_its_missing_files(self):
        files = {"d/a": b"1", "d/b": b"22", "d/c": b"333", "d/e": b"4444"}

        self.assertEqual(
            self.lines(files, {"z": b"1"}), [("d/b", 1), ("d/c", 1), ("d/e", 1)]
        )

    def test_small_folders_are_not_collapsed(self):
        self.assertEqual(self.lines({"d/a": b"1", "d/b": b"22"}), [("d/a", 1), ("d/b", 1)])


class FormattingTest(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual(human_size(0), "0 B")
        self.assertEqual(human_size(999), "999 B")
        self.assertEqual(human_size(2048), "2.0 KB")
        self.assertEqual(human_size(5 * 1024**3), "5.0 GB")

    def test_control_characters_in_names_cannot_drive_the_terminal(self):
        self.assertEqual(printable("a\x1b[2J\nb"), "a\\x1b[2J\\nb")
        self.assertEqual(printable("фото.jpg"), "фото.jpg")
        self.assertEqual(printable("bad\udcff"), "bad\\udcff")


if __name__ == "__main__":
    unittest.main()
