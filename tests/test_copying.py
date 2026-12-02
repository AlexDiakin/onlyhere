import os
import stat
import unittest

from onlyhere.copying import copy_files
from onlyhere.matching import UsageError, check

from .helpers import TreeTestCase


class CopyTest(TreeTestCase):
    def run_copy(self, source_files, destination_files=None):
        source = self.tree("card", source_files)
        destination = self.tree("rescue", destination_files or {})
        result = check(source, [self.tree("lib", {})])
        report = copy_files(result.files, result.source, destination)
        return report, source, destination

    def test_copies_keep_their_folders_and_content(self):
        report, source, destination = self.run_copy({"a/b/c.txt": b"data"})

        self.assertEqual((destination / "a/b/c.txt").read_bytes(), b"data")
        self.assertEqual(report.copied, [str(destination / "a/b/c.txt")])
        self.assertEqual(report.failed, [])
        self.assertEqual((source / "a/b/c.txt").read_bytes(), b"data")

    def test_existing_files_are_never_overwritten(self):
        _, _, destination = self.run_copy({"x.txt": b"new"}, {"x.txt": b"old", "x (2).txt": b"older"})

        self.assertEqual((destination / "x.txt").read_bytes(), b"old")
        self.assertEqual((destination / "x (2).txt").read_bytes(), b"older")
        self.assertEqual((destination / "x (3).txt").read_bytes(), b"new")

    def test_identical_file_already_there_is_not_duplicated(self):
        report, _, destination = self.run_copy({"x": b"same"}, {"x": b"same"})

        self.assertEqual(report.already_there, 1)
        self.assertEqual(report.copied, [])
        self.assertEqual([p.name for p in destination.iterdir()], ["x"])

    def test_a_file_in_the_way_of_a_folder_is_a_failure_not_a_crash(self):
        report, _, _ = self.run_copy({"d/x": b"1", "y": b"2"}, {"d": b"i am a file"})

        self.assertEqual(len(report.failed), 1)
        self.assertEqual(len(report.copied), 1)

    def test_destination_inside_source_is_refused(self):
        source = self.tree("card", {"a": b"1"})
        result = check(source, [self.tree("lib", {})])

        with self.assertRaises(UsageError):
            copy_files(result.files, result.source, source / "rescue")
        self.assertFalse((source / "rescue").exists())

    def test_symlink_in_destination_cannot_lead_back_into_the_source(self):
        source = self.tree("card", {"d/x": b"1"})
        destination = self.tree("rescue", {})
        (destination / "d").symlink_to(source / "d", target_is_directory=True)
        result = check(source, [self.tree("lib", {})])

        report = copy_files(result.files, result.source, destination)

        self.assertEqual(len(report.failed), 1)
        self.assertEqual([p.name for p in (source / "d").iterdir()], ["x"])


@unittest.skipUnless(os.name == "posix", "POSIX permission bits")
class CopiedPermissionsTest(TreeTestCase):
    def copy_with_mode(self, mode):
        source = self.tree("card", {"tool": b"program"})
        (source / "tool").chmod(mode)
        destination = self.tree("rescue", {})
        result = check(source, [self.tree("lib", {})])
        copy_files(result.files, result.source, destination)
        return stat.S_IMODE((destination / "tool").stat().st_mode)

    def test_setuid_setgid_and_sticky_bits_are_not_carried_over(self):
        # a copy made by a privileged user must not become a setuid program
        self.assertEqual(self.copy_with_mode(0o7755), 0o755)

    def test_ordinary_permissions_are_kept(self):
        self.assertEqual(self.copy_with_mode(0o640), 0o640)

    def test_modification_time_is_kept(self):
        source = self.tree("card", {"old": b"data"})
        os.utime(source / "old", (1_000_000_000, 1_000_000_000))
        destination = self.tree("rescue", {})
        result = check(source, [self.tree("lib", {})])

        copy_files(result.files, result.source, destination)

        self.assertEqual(int((destination / "old").stat().st_mtime), 1_000_000_000)


if __name__ == "__main__":
    unittest.main()
