"""Command line interface."""

import argparse
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .copying import check_destination, copy_files
from .matching import UsageError, check
from .report import (
    EXIT_CODES, missing_files, plural, printable, render_text, to_data, verdict,
)

EPILOG = """\
exit codes:
  0  every checked file also exists in a library
  1  at least one file does not
  2  could not check (bad arguments, unreadable files, nothing to check)

example:
  onlyhere /media/sdcard --in ~/Pictures --in /mnt/nas/photos
"""


class Progress:
    """A single, self-erasing counter on an interactive terminal."""

    def __init__(self, stream):
        self.stream = stream
        self.enabled = stream.isatty()
        self.count = 0
        self.last = 0.0

    def __call__(self):
        self.count += 1
        if self.enabled and time.monotonic() - self.last > 0.2:
            self.last = time.monotonic()
            self.stream.write(f"\rReading files: {self.count}")
            self.stream.flush()

    def clear(self):
        if self.enabled and self.last:
            self.stream.write("\r" + " " * 40 + "\r")
            self.stream.flush()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="onlyhere",
        description="Find the files that exist nowhere else, before you wipe them. "
        "Files are compared by content; names and folders do not matter. "
        "Nothing is ever deleted or modified.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", type=Path, help="file or folder you are about to wipe")
    parser.add_argument(
        "--in", dest="libraries", type=Path, action="append", required=True,
        metavar="FOLDER", help="folder that is supposed to hold copies (repeatable)",
    )
    parser.add_argument(
        "--copy-to", type=Path, metavar="FOLDER",
        help="copy the files that would be lost into FOLDER (never overwrites)",
    )
    parser.add_argument(
        "--accept-metadata", action="store_true",
        help="treat pictures that differ only in metadata as preserved",
    )
    parser.add_argument(
        "--no-archives", action="store_true", help="do not look inside zip and tar files"
    )
    parser.add_argument(
        "--include-system", action="store_true",
        help="also check clutter such as .DS_Store and Thumbs.db",
    )
    parser.add_argument("--all", action="store_true", help="list every file, without folding")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--version", action="version", version=f"onlyhere {__version__}")
    return parser


def run(arguments: argparse.Namespace) -> int:
    if arguments.copy_to:
        # refuse a bad destination before spending an hour reading files
        check_destination(arguments.source.resolve(), arguments.copy_to)
    progress = Progress(sys.stderr)
    try:
        result = check(
            arguments.source,
            arguments.libraries,
            include_system=arguments.include_system,
            archives=not arguments.no_archives,
            on_read=progress,
        )
    finally:
        progress.clear()

    copies = None
    if arguments.copy_to:
        lost = missing_files(result, arguments.accept_metadata)
        copies = copy_files(lost, result.source, arguments.copy_to)

    if arguments.json:
        data = to_data(result, arguments.accept_metadata)
        if copies:
            data["copy_report"] = asdict(copies)
        output = json.dumps(data, indent=2)
    else:
        output = render_text(result, arguments.accept_metadata, arguments.all)
        if copies:
            output += "\n" + describe_copies(copies, arguments.copy_to)
    write_report(output)

    if copies and copies.failed:
        return 2
    return EXIT_CODES[verdict(result, arguments.accept_metadata)]


def describe_copies(copies, destination) -> str:
    if not (copies.copied or copies.already_there or copies.failed):
        return "\nNothing to copy."
    lines = [
        f"\nCopied {plural(len(copies.copied), 'file')} to {printable(str(destination))} "
        "and verified each one."
    ]
    if copies.already_there:
        lines.append(f"{plural(copies.already_there, 'file')} already there.")
    if copies.failed:
        lines.append(f"Failed to copy {plural(len(copies.failed), 'file')}:")
        lines += [f"  {printable(failure)}" for failure in copies.failed]
    else:
        lines.append("Run the check again with --in pointing at the copies to confirm.")
    return "\n".join(lines)


def discard_stdout() -> None:
    """Stop Python from complaining again when it flushes stdout at exit."""
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, sys.stdout.fileno())


def write_report(text: str) -> None:
    try:
        print(text, flush=True)
    except BrokenPipeError:
        discard_stdout()  # the reader has seen enough; the exit code still counts
    except OSError:
        discard_stdout()
        raise


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    arguments = build_parser().parse_args(argv)
    try:
        return run(arguments)
    except (UsageError, OSError) as error:
        print(f"onlyhere: error: {printable(str(error))}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nonlyhere: interrupted, nothing was concluded", file=sys.stderr)
        return 130
