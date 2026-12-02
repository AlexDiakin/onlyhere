"""Copy missing files somewhere safe, without ever overwriting anything."""

import hashlib
import itertools
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from .matching import CHUNK_SIZE, FileResult, UsageError, describe, file_digest


@dataclass
class CopyReport:
    copied: "list[str]" = field(default_factory=list)
    already_there: int = 0
    failed: "list[str]" = field(default_factory=list)


def _is_within(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def check_destination(source: Path, destination: Path) -> Path:
    resolved = destination.resolve()
    if _is_within(resolved, source):
        raise UsageError("the copy destination must be outside the source")
    if resolved.exists() and not resolved.is_dir():
        raise UsageError(f"the copy destination is not a folder: {destination}")
    return resolved


def _numbered(target: Path):
    yield target
    for number in itertools.count(2):
        yield target.with_name(f"{target.stem} ({number}){target.suffix}")


def _write_verified(source: Path, target: Path) -> None:
    """Copy source to a new file and read it back to make sure it matches.

    Raises FileExistsError, leaving it untouched, if target already exists.
    """
    with open(source, "rb") as reader, open(target, "xb") as writer:
        try:
            hasher = hashlib.sha256()
            while chunk := reader.read(CHUNK_SIZE):
                hasher.update(chunk)
                writer.write(chunk)
            writer.flush()
            os.fsync(writer.fileno())
            writer.close()
            if file_digest(target) != hasher.hexdigest():
                raise OSError("the copy does not match the original")
        except BaseException:
            writer.close()
            target.unlink()  # only ever the partial file created above
            raise
    _keep_harmless_metadata(source, target)


def _keep_harmless_metadata(source: Path, target: Path) -> None:
    """Keep permissions and times, but never anything that grants power.

    shutil.copystat would also copy the setuid and setgid bits and extended
    attributes such as file capabilities. A copy made by a privileged user
    from an untrusted drive must not become a privileged program.
    """
    try:
        info = source.stat()
        os.chmod(target, stat.S_IMODE(info.st_mode) & 0o777)
        os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns))
    except OSError:
        pass  # the content is safe; some filesystems cannot keep these


def _holds_same_content(target: Path, file: FileResult) -> bool:
    if target.is_symlink() or not target.is_file():
        return False
    info = target.stat()
    if (info.st_dev, info.st_ino) == file.entry.identity:
        return False
    return info.st_size == file.entry.size and file_digest(target) == file_digest(
        file.entry.path
    )


def copy_files(
    files: Sequence[FileResult], source: Path, destination: Path
) -> CopyReport:
    destination = check_destination(source, destination)
    report = CopyReport()
    for file in files:
        wanted = destination / file.path
        try:
            # a symlink inside the destination must not lead back into the source
            if source.is_dir() and _is_within(wanted.parent.resolve(), source):
                raise OSError("the destination folder points into the source")
            wanted.parent.mkdir(parents=True, exist_ok=True)
            for target in _numbered(wanted):
                if os.path.lexists(target):
                    if _holds_same_content(target, file):
                        report.already_there += 1
                        break
                    continue
                try:
                    _write_verified(file.entry.path, target)
                except FileExistsError:
                    continue
                report.copied.append(str(target))
                break
        except OSError as error:
            report.failed.append(describe(file.entry.path, error))
    return report
