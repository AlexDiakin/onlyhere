import os
import tempfile
import unittest
from pathlib import Path


class TreeTestCase(unittest.TestCase):
    """A test with a temporary directory and a way to fill it with files."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def tree(self, name, files):
        root = self.tmp / name
        root.mkdir(parents=True, exist_ok=True)
        for relative, data in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return root


def can_enforce_permissions():
    return os.name == "posix" and os.geteuid() != 0
