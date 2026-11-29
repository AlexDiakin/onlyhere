import os
import unittest

from onlyhere.matching import Status, UsageError, check

from .helpers import TreeTestCase, can_enforce_permissions


def statuses(result):
    return {f.path: f.status for f in result.files}


class ContentMatchingTest(TreeTestCase):
    def test_renamed_and_moved_file_counts_as_copied(self):
        source = self.tree("card", {"DCIM/IMG_1.dat": b"holiday"})
        library = self.tree("lib", {"2024/summer/beach.dat": b"holiday"})

        result = check(source, [library])

        self.assertEqual(statuses(result), {"DCIM/IMG_1.dat": Status.COPIED})
        self.assertEqual(result.files[0].where, str(library / "2024/summer/beach.dat"))

    def test_same_name_with_different_content_is_only_here(self):
        source = self.tree("card", {"a.txt": b"new text"})
        library = self.tree("lib", {"a.txt": b"old text"})

        self.assertEqual(statuses(check(source, [library])), {"a.txt": Status.ONLY_HERE})

    def test_any_of_several_libraries_may_hold_the_copy(self):
        source = self.tree("card", {"a": b"1", "b": b"22"})
        first = self.tree("one", {"x": b"1"})
        second = self.tree("two", {"y": b"22"})

        result = check(source, [first, second])

        self.assertEqual(set(statuses(result).values()), {Status.COPIED})

    def test_two_copies_inside_the_source_do_not_back_each_other_up(self):
        source = self.tree("card", {"a": b"same", "b": b"same"})
        library = self.tree("lib", {"z": b"other"})

        self.assertEqual(set(statuses(check(source, [library])).values()), {Status.ONLY_HERE})

    def test_single_file_can_be_the_source(self):
        source = self.tree("card", {"a": b"1"}) / "a"
        library = self.tree("lib", {"b": b"1"})

        self.assertEqual(statuses(check(source, [library])), {"a": Status.COPIED})


class NeverCountsItselfTest(TreeTestCase):
    def test_source_nested_in_library_is_not_its_own_copy(self):
        library = self.tree("pictures", {"old/a": b"only", "old/b": b"kept", "2024/b": b"kept"})

        result = check(library / "old", [library])

        self.assertEqual(statuses(result), {"a": Status.ONLY_HERE, "b": Status.COPIED})

    def test_hard_link_is_not_a_second_copy(self):
        source = self.tree("card", {"a": b"data"})
        library = self.tree("lib", {})
        os.link(source / "a", library / "a")

        self.assertEqual(statuses(check(source, [library])), {"a": Status.ONLY_HERE})

    def test_symlink_in_library_is_not_a_copy(self):
        source = self.tree("card", {"a": b"data"})
        library = self.tree("lib", {})
        (library / "link").symlink_to(source / "a")
        (library / "dirlink").symlink_to(source, target_is_directory=True)

        self.assertEqual(statuses(check(source, [library])), {"a": Status.ONLY_HERE})

    def test_library_inside_source_is_refused(self):
        source = self.tree("card", {"backup/a": b"1", "a": b"1"})

        with self.assertRaises(UsageError):
            check(source, [source / "backup"])

    def test_library_equal_to_source_is_refused(self):
        source = self.tree("card", {"a": b"1"})

        with self.assertRaises(UsageError):
            check(source, [source])


class BadInputTest(TreeTestCase):
    def test_missing_source_is_refused(self):
        with self.assertRaises(UsageError):
            check(self.tmp / "nope", [self.tree("lib", {})])

    def test_missing_library_is_refused(self):
        with self.assertRaises(UsageError):
            check(self.tree("card", {"a": b"1"}), [self.tmp / "nope"])

    def test_library_must_be_a_directory(self):
        library = self.tree("lib", {"a": b"1"}) / "a"
        with self.assertRaises(UsageError):
            check(self.tree("card", {"a": b"1"}), [library])


class IgnoredEntriesTest(TreeTestCase):
    def test_system_clutter_empty_files_and_symlinks_are_counted_not_checked(self):
        source = self.tree("card", {
            ".DS_Store": b"x", "d/Thumbs.db": b"y", "._a": b"z",
            "System Volume Information/idx": b"q", "empty": b"", "real": b"r",
        })
        (source / "link").symlink_to(source / "real")

        result = check(source, [self.tree("lib", {})])

        self.assertEqual(list(statuses(result)), ["real"])
        self.assertEqual(result.ignored["system"], 4)
        self.assertEqual(result.ignored["empty"], 1)
        self.assertEqual(result.ignored["symlink"], 1)

    def test_system_files_can_be_included(self):
        source = self.tree("card", {".DS_Store": b"x"})

        result = check(source, [self.tree("lib", {})], include_system=True)

        self.assertEqual(list(statuses(result)), [".DS_Store"])


@unittest.skipUnless(can_enforce_permissions(), "needs a non-root POSIX user")
class UnreadableTest(TreeTestCase):
    def lock(self, path):
        mode = path.stat().st_mode
        path.chmod(0)
        self.addCleanup(path.chmod, mode)

    def test_unreadable_source_file_is_reported_as_unreadable(self):
        source = self.tree("card", {"a": b"data"})
        library = self.tree("lib", {"b": b"data"})
        self.lock(source / "a")

        self.assertEqual(statuses(check(source, [library])), {"a": Status.UNREADABLE})

    def test_unlistable_source_folder_is_an_error(self):
        source = self.tree("card", {"secret/a": b"data"})
        self.lock(source / "secret")

        result = check(source, [self.tree("lib", {})])

        self.assertEqual(len(result.errors), 1)

    def test_unreadable_library_file_is_a_warning_not_a_copy(self):
        source = self.tree("card", {"a": b"data"})
        library = self.tree("lib", {"b": b"data"})
        self.lock(library / "b")

        result = check(source, [library])

        self.assertEqual(statuses(result), {"a": Status.ONLY_HERE})
        self.assertEqual(len(result.warnings), 1)


if __name__ == "__main__":
    unittest.main()
