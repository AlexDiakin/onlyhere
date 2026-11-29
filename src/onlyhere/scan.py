"""Walk a directory tree without following links or touching special files."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

SYSTEM_FILES = {".ds_store", "thumbs.db", "desktop.ini"}
SYSTEM_DIRS = {".spotlight-v100", ".fseventsd", "system volume information"}


@dataclass(frozen=True)
class Entry:
    path: Path
    size: int
    device: int
    inode: int

    @classmethod
    def from_stat(cls, path: Path, info: os.stat_result) -> "Entry":
        return cls(path, info.st_size, info.st_dev, info.st_ino)

    @property
    def identity(self) -> tuple:
        """Equal for two entries that are the same file on disk."""
        if not self.inode:
            return (self.device, str(self.path))
        return (self.device, self.inode)


def is_system_name(name: str, is_dir: bool) -> bool:
    lowered = name.lower()
    if is_dir:
        return lowered in SYSTEM_DIRS
    return lowered in SYSTEM_FILES or name.startswith("._")


def walk(
    root: Path,
    on_error: Callable[[Path, OSError], None],
    on_skip: Callable[[str], None] = lambda reason: None,
    include_system: bool = True,
) -> Iterator[Entry]:
    """Yield every regular file under root, in a stable order.

    Symlinks are never followed. Skipped entries are reported to on_skip as
    "system", "symlink" or "special"; unreadable ones to on_error.
    """
    pending = [root]
    while pending:
        folder = pending.pop()
        try:
            with os.scandir(folder) as scanner:
                names = sorted(item.name for item in scanner)
        except OSError as error:
            on_error(folder, error)
            continue
        subfolders = []
        for name in names:
            path = folder / name
            try:
                # lstat, not DirEntry.stat(): on Windows the latter has no inode
                info = os.lstat(path)
            except OSError as error:
                on_error(path, error)
                continue
            is_dir = stat.S_ISDIR(info.st_mode)
            if stat.S_ISLNK(info.st_mode):
                on_skip("symlink")
            elif not include_system and is_system_name(name, is_dir):
                on_skip("system")
            elif is_dir:
                subfolders.append(path)
            elif stat.S_ISREG(info.st_mode):
                yield Entry.from_stat(path, info)
            else:
                on_skip("special")
        pending.extend(reversed(subfolders))
