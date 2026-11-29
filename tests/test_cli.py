import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from onlyhere.cli import main

from .helpers import TreeTestCase, can_enforce_permissions
from .pictures import jpeg


class CliTestCase(TreeTestCase):
    def run_cli(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main([str(a) for a in arguments])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()


class ExitCodeTest(CliTestCase):
    def test_everything_copied_is_zero(self):
        source = self.tree("card", {"a": b"1"})
        code, out, _ = self.run_cli(source, "--in", self.tree("lib", {"b": b"1"}))

        self.assertEqual(code, 0)
        self.assertIn("OK:", out)

    def test_something_only_here_is_one_and_is_named(self):
        source = self.tree("card", {"keep.txt": b"1"})
        code, out, _ = self.run_cli(source, "--in", self.tree("lib", {}))

        self.assertEqual(code, 1)
        self.assertIn("keep.txt", out)
        self.assertIn("NOT SAFE", out)

    def test_empty_source_is_not_a_success(self):
        # an unmounted card looks like an empty folder
        code, out, _ = self.run_cli(self.tree("card", {}), "--in", self.tree("lib", {}))

        self.assertEqual(code, 2)
        self.assertIn("NOTHING CHECKED", out)

    def test_wrong_arguments_are_two(self):
        code, _, err = self.run_cli(self.tmp / "nope", "--in", self.tmp)

        self.assertEqual(code, 2)
        self.assertIn("source does not exist", err)

        code, _, _ = self.run_cli(self.tmp)
        self.assertEqual(code, 2)

    @unittest.skipUnless(can_enforce_permissions(), "needs a non-root POSIX user")
    def test_unreadable_folder_is_never_a_success(self):
        source = self.tree("card", {"a": b"1", "locked/b": b"2"})
        (source / "locked").chmod(0)
        self.addCleanup((source / "locked").chmod, 0o755)

        code, out, _ = self.run_cli(source, "--in", self.tree("lib", {"a": b"1"}))

        self.assertEqual(code, 2)
        self.assertIn("INCOMPLETE", out)


class OptionTest(CliTestCase):
    def test_metadata_differences_fail_unless_accepted(self):
        source = self.tree("card", {"a.jpg": jpeg(exif=b"date")})
        library = self.tree("lib", {"a.jpg": jpeg()})

        code, out, _ = self.run_cli(source, "--in", library)
        self.assertEqual(code, 1)
        self.assertIn("different metadata", out)

        code, _, _ = self.run_cli(source, "--in", library, "--accept-metadata")
        self.assertEqual(code, 0)

    def test_json_output(self):
        source = self.tree("card", {"a": b"1", "b": b"22", ".DS_Store": b"x"})
        library = self.tree("lib", {"z": b"1"})

        code, out, _ = self.run_cli(source, "--in", library, "--json")
        data = json.loads(out)

        self.assertEqual(code, 1)
        self.assertEqual(data["verdict"], "not-safe")
        self.assertEqual(data["counts"], {"copied": 1, "metadata-differs": 0,
                                          "only-here": 1, "unreadable": 0})
        self.assertEqual(data["ignored"], {"system": 1})
        self.assertEqual(data["files"][1]["path"], "b")

    def test_copy_to_rescues_missing_files_and_a_rerun_is_clean(self):
        source = self.tree("card", {"a": b"1", "d/b": b"22"})
        library = self.tree("lib", {"z": b"1"})

        code, out, _ = self.run_cli(source, "--in", library, "--copy-to", library / "rescued")
        self.assertEqual(code, 1)
        self.assertIn("Copied 1 file", out)
        self.assertEqual((library / "rescued/d/b").read_bytes(), b"22")

        code, _, _ = self.run_cli(source, "--in", library)
        self.assertEqual(code, 0)

    def test_copy_on_the_same_disk_is_pointed_out(self):
        source = self.tree("card", {"a": b"1"})
        _, out, _ = self.run_cli(source, "--in", self.tree("lib", {"b": b"1"}))

        self.assertIn("same disk", out)


class RealProcessTest(TreeTestCase):
    def test_module_runs_and_survives_awkward_names_on_a_narrow_console(self):
        name = "фото\n.txt" if os.name == "posix" else "фото.txt"
        source = self.tree("card", {name: b"1"})
        environment = dict(os.environ, PYTHONIOENCODING="ascii",
                           PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))

        done = subprocess.run(
            [sys.executable, "-m", "onlyhere", str(source), "--in", str(self.tree("lib", {}))],
            env=environment, capture_output=True,
        )

        self.assertEqual(done.returncode, 1, done.stderr.decode())
        self.assertIn(b"NOT SAFE", done.stdout)
        self.assertEqual(done.stderr, b"")


@unittest.skipUnless(os.name == "posix", "POSIX pipe behaviour")
class BrokenOutputTest(TreeTestCase):
    def start(self, stdout):
        source = self.tree("card", {f"file-{n:04}-{'x' * 60}": str(n).encode() for n in range(1500)})
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
        return subprocess.Popen(
            [sys.executable, "-m", "onlyhere", str(source), "--in", str(self.tree("lib", {})), "--all"],
            env=environment, stdout=stdout, stderr=subprocess.PIPE,
        )

    def test_reader_closing_early_keeps_the_verdict_and_stays_quiet(self):
        process = self.start(subprocess.PIPE)
        process.stdout.close()  # like piping into `head`
        errors = process.stderr.read()
        process.stderr.close()

        self.assertEqual(errors, b"")
        self.assertEqual(process.wait(), 1)

    @unittest.skipUnless(os.path.exists("/dev/full"), "needs /dev/full")
    def test_report_that_cannot_be_written_is_an_error(self):
        with open("/dev/full", "wb") as full:
            process = self.start(full)
            _, errors = process.communicate()

        self.assertEqual(process.returncode, 2)
        self.assertIn(b"No space left", errors)
        self.assertNotIn(b"Exception ignored", errors)


if __name__ == "__main__":
    unittest.main()
