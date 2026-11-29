import unittest
from pathlib import Path

from onlyhere.scan import Entry


class IdentityTest(unittest.TestCase):
    def test_files_without_inode_numbers_are_told_apart_by_path(self):
        # some network filesystems report inode 0 for everything
        first = Entry(Path("/mnt/a"), 1, 5, 0)
        second = Entry(Path("/mnt/b"), 1, 5, 0)

        self.assertNotEqual(first.identity, second.identity)
        self.assertEqual(first.identity, Entry(Path("/mnt/a"), 1, 5, 0).identity)


if __name__ == "__main__":
    unittest.main()
