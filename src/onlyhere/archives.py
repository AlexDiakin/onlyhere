"""Read the members of zip and tar files without extracting anything to disk."""

import lzma
import tarfile
import zipfile
import zlib
from pathlib import Path
from typing import BinaryIO, Callable

TAR_EXTENSIONS = (".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz")
# everything a damaged, encrypted or exotic archive can raise while being read
ARCHIVE_ERRORS = (
    OSError, EOFError, ValueError, RuntimeError, NotImplementedError,
    zipfile.BadZipFile, tarfile.TarError, zlib.error, lzma.LZMAError,
)


def is_archive(name: str) -> bool:
    return name.lower().endswith((".zip",) + TAR_EXTENSIONS)


def visit_members(
    path: Path,
    wanted: Callable[[str, int], bool],
    handle: Callable[[str, BinaryIO], None],
    on_error: Callable[[Path, Exception], None],
) -> None:
    """Call handle(name, stream) for each member that wanted(name, size) accepts.

    Problems are reported to on_error, at most once per archive.
    """
    try:
        if path.name.lower().endswith(".zip"):
            _visit_zip(path, wanted, handle)
        else:
            _visit_tar(path, wanted, handle)
    except ARCHIVE_ERRORS as error:
        on_error(path, error)


def _visit_zip(path, wanted, handle):
    failure = None
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if info.is_dir() or not wanted(info.filename, info.file_size):
                continue
            # one unreadable member must not hide the others
            try:
                with archive.open(info) as stream:
                    handle(info.filename, stream)
            except ARCHIVE_ERRORS as error:
                failure = error
    if failure:
        raise failure


def _visit_tar(path, wanted, handle):
    # stream mode: compressed tars are decompressed once, front to back
    with tarfile.open(path, mode="r|*") as archive:
        for member in archive:
            if member.isreg() and wanted(member.name, member.size):
                handle(member.name, archive.extractfile(member))
