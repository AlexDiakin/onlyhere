"""Decide, for every file in the source, whether it also exists in a library."""

import hashlib
import os
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import BinaryIO, Callable, Sequence

from .archives import is_archive, visit_members
from .media import JPEG_EXTENSIONS, fingerprint, is_picture, jpeg_data_size
from .scan import Entry, walk

CHUNK_SIZE = 1024 * 1024


class UsageError(Exception):
    """The requested check cannot be carried out as asked."""


class Status(str, Enum):
    COPIED = "copied"
    METADATA_DIFFERS = "metadata-differs"
    ONLY_HERE = "only-here"
    UNREADABLE = "unreadable"


@dataclass
class FileResult:
    path: str
    entry: Entry
    status: Status = Status.ONLY_HERE
    where: "str | None" = None
    same_disk: bool = False


@dataclass
class Result:
    source: Path
    files: "list[FileResult]" = field(default_factory=list)
    errors: "list[str]" = field(default_factory=list)
    warnings: "list[str]" = field(default_factory=list)
    ignored: Counter = field(default_factory=Counter)
    on_read: Callable[[], None] = lambda: None

    def with_status(self, status: Status) -> "list[FileResult]":
        return [f for f in self.files if f.status is status]


def describe(path: Path, error: Exception) -> str:
    reason = getattr(error, "strerror", None) or str(error)
    return f"{path}: {reason}"


def digest(stream: BinaryIO) -> str:
    hasher = hashlib.sha256()
    while chunk := stream.read(CHUNK_SIZE):
        hasher.update(chunk)
    return hasher.hexdigest()


def file_digest(path: Path) -> str:
    with open(path, "rb") as stream:
        return digest(stream)


def resolve_roots(source: Path, libraries: Sequence[Path]) -> "tuple[Path, list[Path]]":
    if not source.exists():
        raise UsageError(f"source does not exist: {source}")
    source = source.resolve()
    if not libraries:
        raise UsageError("at least one library folder is required")
    resolved = []
    for library in libraries:
        if not library.is_dir():
            raise UsageError(f"library is not a folder: {library}")
        library = library.resolve()
        if library == source or source in library.parents:
            raise UsageError(
                f"library {library} is inside the source, "
                "so wiping the source would destroy it too"
            )
        resolved.append(library)
    return source, resolved


def collect_source(result: Result, include_system: bool) -> "set[tuple[int, int]]":
    """Fill result.files and return the identities of every file in the source."""
    source = result.source
    identities = set()

    def on_error(path, error):
        result.errors.append(describe(path, error))

    def on_skip(reason):
        result.ignored[reason] += 1

    if source.is_file():
        root = source.parent
        entries = [Entry.from_stat(source, os.stat(source))]
    else:
        root = source
        entries = walk(source, on_error, on_skip, include_system)

    for entry in entries:
        identities.add(entry.identity)
        if entry.size == 0:
            result.ignored["empty"] += 1
            continue
        result.files.append(FileResult(entry.path.relative_to(root).as_posix(), entry))
    return identities


def library_entries(
    result: Result, libraries: "list[Path]", own: "set[tuple[int, int]]"
) -> "list[Entry]":
    def on_error(path, error):
        result.warnings.append(describe(path, error))

    return [
        entry
        for library in libraries
        for entry in walk(library, on_error)
        # a source file (or a hard link to one) is not a copy of itself
        if entry.identity not in own
    ]


def mark(files: "list[FileResult]", status: Status, where: str, device: int) -> None:
    for file in files:
        file.status = status
        file.where = where
        file.same_disk = device == file.entry.device


def match_identical(result: Result, library: "list[Entry]") -> None:
    """Mark source files that have a byte-for-byte copy as a library file."""
    wanted: "dict[int, list[FileResult]]" = defaultdict(list)
    for file in result.files:
        wanted[file.entry.size].append(file)

    candidates: "dict[int, list[Entry]]" = defaultdict(list)
    for entry in library:
        if entry.size in wanted:
            candidates[entry.size].append(entry)

    for size, files in wanted.items():
        if size not in candidates:
            continue
        unmatched: "dict[str, list[FileResult]]" = defaultdict(list)
        for file in files:
            result.on_read()
            try:
                unmatched[file_digest(file.entry.path)].append(file)
            except OSError as error:
                file.status = Status.UNREADABLE
                result.warnings.append(describe(file.entry.path, error))
        source_device = files[0].entry.device
        # prefer a copy on another disk: it survives formatting this one
        for entry in sorted(candidates[size], key=lambda e: e.device == source_device):
            if not unmatched:
                break
            result.on_read()
            try:
                key = file_digest(entry.path)
            except OSError as error:
                result.warnings.append(describe(entry.path, error))
                continue
            mark(unmatched.pop(key, []), Status.COPIED, str(entry.path), entry.device)


def match_in_archives(result: Result, library: "list[Entry]") -> None:
    """Mark still unmatched files that have an identical copy inside an archive."""
    unmatched: "dict[int, dict[str, list[FileResult]]]" = {}
    for file in result.with_status(Status.ONLY_HERE):
        result.on_read()
        try:
            key = file_digest(file.entry.path)
        except OSError as error:
            file.status = Status.UNREADABLE
            result.warnings.append(describe(file.entry.path, error))
            continue
        unmatched.setdefault(file.entry.size, {}).setdefault(key, []).append(file)

    def on_error(path, error):
        result.warnings.append(describe(path, error))

    for entry in library:
        if not any(unmatched.values()):
            return
        if not is_archive(entry.path.name):
            continue

        sizes = {}

        def wanted(name, size):
            sizes[name] = size
            return bool(unmatched.get(size))

        def handle(name, stream):
            result.on_read()
            found = unmatched[sizes[name]].pop(digest(stream), [])
            mark(found, Status.COPIED, f"{entry.path}!{name}", entry.device)

        visit_members(entry.path, wanted, handle, on_error)


def picture_fingerprint(path: Path) -> "str | None":
    with open(path, "rb") as stream:
        return fingerprint(stream, path.name)


def data_size(entry: Entry) -> "int | None":
    """The cheap pre-check for JPEG files; None for anything else."""
    if not entry.path.name.lower().endswith(JPEG_EXTENSIONS):
        return None
    with open(entry.path, "rb") as stream:
        return jpeg_data_size(stream, entry.size)


def match_pictures(result: Result, library: "list[Entry]", archives: bool) -> None:
    """Mark pictures whose image data exists elsewhere with other metadata."""
    unmatched: "dict[str, list[FileResult]]" = defaultdict(list)
    jpeg_sizes = set()
    for file in result.with_status(Status.ONLY_HERE):
        if not is_picture(file.entry.path.name):
            continue
        try:
            key = picture_fingerprint(file.entry.path)
            jpeg_sizes.add(data_size(file.entry))
        except OSError as error:
            file.status = Status.UNREADABLE
            result.warnings.append(describe(file.entry.path, error))
            continue
        if key:
            unmatched[key].append(file)

    def on_error(path, error):
        result.warnings.append(describe(path, error))

    for entry in library:
        if not unmatched:
            return
        if is_picture(entry.path.name):
            result.on_read()
            try:
                size = data_size(entry)
                if size is not None and size not in jpeg_sizes:
                    continue  # cannot match, no need to read it all
                key = picture_fingerprint(entry.path)
            except OSError as error:
                on_error(entry.path, error)
                continue
            found = unmatched.pop(key, [])
            mark(found, Status.METADATA_DIFFERS, str(entry.path), entry.device)
        elif archives and is_archive(entry.path.name):

            def handle(name, stream):
                result.on_read()
                found = unmatched.pop(fingerprint(stream, name), [])
                where = f"{entry.path}!{name}"
                mark(found, Status.METADATA_DIFFERS, where, entry.device)

            visit_members(entry.path, lambda name, size: is_picture(name), handle, on_error)


def check(
    source: Path,
    libraries: Sequence[Path],
    include_system: bool = False,
    archives: bool = True,
    on_read: Callable[[], None] = lambda: None,
) -> Result:
    source, resolved = resolve_roots(Path(source), [Path(p) for p in libraries])
    result = Result(source, on_read=on_read)
    own = collect_source(result, include_system)
    library = library_entries(result, resolved, own)
    match_identical(result, library)
    if archives:
        match_in_archives(result, library)
    match_pictures(result, library, archives)
    # an archive may be read twice; report each problem once
    result.warnings = list(dict.fromkeys(result.warnings))
    return result
