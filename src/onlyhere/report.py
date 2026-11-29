"""Turn a Result into text for people or JSON for programs."""

from collections import Counter

from .matching import FileResult, Result, Status

LINE_LIMIT = 40
COLLAPSE_AT = 3
IGNORED_LABELS = {
    "system": "system file", "empty": "empty file",
    "symlink": "symlink", "special": "special file",
}
EXIT_CODES = {"ok": 0, "not-safe": 1, "incomplete": 2, "empty": 2}


def missing_files(result: Result, accept_metadata: bool) -> "list[FileResult]":
    """Files that would be lost, wholly or partly, if the source were wiped."""
    lost = {Status.ONLY_HERE}
    if not accept_metadata:
        lost.add(Status.METADATA_DIFFERS)
    return [f for f in result.files if f.status in lost]


def verdict(result: Result, accept_metadata: bool) -> str:
    if missing_files(result, accept_metadata):
        return "not-safe"
    if result.errors or result.with_status(Status.UNREADABLE):
        return "incomplete"
    if not result.files:
        return "empty"
    return "ok"


def printable(text: str) -> str:
    """Escape control characters, which file names are allowed to contain."""
    return "".join(c if c.isprintable() else repr(c)[1:-1] for c in text)


def human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    value = float(size)
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024
        if value < 1024 or unit == "TB":
            break
    return f"{value:.1f} {unit}"


def plural(count: int, word: str, many: str = "") -> str:
    return f"{count} {word if count == 1 else many or word + 's'}"


def _folders(path: str) -> "list[str]":
    parts = path.split("/")[:-1]
    return ["/".join(parts[: i + 1]) + "/" for i in range(len(parts))]


def collapse(result: Result) -> "list[tuple[str, int, int]]":
    """List only-here files, folding folders where every file is missing.

    Returns (label, number of files, total size) sorted by label.
    """
    total, missing = Counter(), Counter()
    for file in result.files:
        for folder in _folders(file.path):
            total[folder] += 1
            missing[folder] += file.status is Status.ONLY_HERE

    lines: "dict[str, list[int]]" = {}
    for file in result.with_status(Status.ONLY_HERE):
        label = next(
            (
                folder
                for folder in _folders(file.path)
                if total[folder] >= COLLAPSE_AT and missing[folder] == total[folder]
            ),
            file.path,
        )
        line = lines.setdefault(label, [0, 0])
        line[0] += 1
        line[1] += file.entry.size
    return [(label, count, size) for label, (count, size) in sorted(lines.items())]


def _section(title: str, lines: "list[str]", show_all: bool) -> "list[str]":
    if not lines:
        return []
    shown = lines if show_all else lines[:LINE_LIMIT]
    output = ["", title] + [f"  {line}" for line in shown]
    if len(lines) > len(shown):
        output.append(f"  ... and {len(lines) - len(shown)} more (use --all)")
    return output


def render_text(result: Result, accept_metadata: bool, show_all: bool) -> str:
    size = sum(f.entry.size for f in result.files)
    out = [
        f"Checked {plural(len(result.files), 'file')} ({human_size(size)}) "
        f"in {printable(str(result.source))}",
        "",
    ]
    for status, label in (
        (Status.COPIED, "have an identical copy"),
        (Status.METADATA_DIFFERS, "same picture, different metadata"),
        (Status.ONLY_HERE, "exist only here"),
        (Status.UNREADABLE, "could not be read"),
    ):
        files = result.with_status(status)
        if files or status in (Status.COPIED, Status.ONLY_HERE):
            weight = human_size(sum(f.entry.size for f in files))
            out.append(f"  {len(files):>6}  {label} ({weight})")

    if show_all:
        only_here = [
            f"{printable(f.path)}  {human_size(f.entry.size)}"
            for f in result.with_status(Status.ONLY_HERE)
        ]
    else:
        only_here = [
            f"{printable(label)}  "
            + (f"all {count} files, " if label.endswith("/") else "")
            + human_size(weight)
            for label, count, weight in collapse(result)
        ]
    out += _section("Only here:", only_here, show_all)
    out += _section(
        "Same picture, different metadata (dates or location may differ):",
        [
            f"{printable(f.path)}  ~  {printable(f.where)}"
            for f in result.with_status(Status.METADATA_DIFFERS)
        ],
        show_all,
    )
    out += _section(
        "Could not be read:",
        [printable(f.path) for f in result.with_status(Status.UNREADABLE)]
        + [printable(error) for error in result.errors],
        show_all,
    )
    out += _section(
        "Warnings (these items were not searched):",
        [printable(w) for w in result.warnings],
        show_all,
    )

    notes = []
    if result.ignored:
        listed = ", ".join(
            plural(count, IGNORED_LABELS[reason])
            for reason, count in sorted(result.ignored.items())
        )
        notes.append(f"Not checked: {listed}.")
    same_disk = sum(f.same_disk for f in result.files)
    if same_disk:
        notes.append(
            f"Note: {plural(same_disk, 'file has its copy', 'files have their copy')} "
            "on the same disk as the source. Formatting that disk would destroy both."
        )
    if notes:
        out += [""] + notes

    lost = len(missing_files(result, accept_metadata))
    summary = {
        "ok": "OK: every checked file also exists elsewhere.",
        "not-safe": f"NOT SAFE: {plural(lost, 'file')} would be lost, wholly or partly.",
        "incomplete": "INCOMPLETE: something could not be read, so nothing is guaranteed.",
        "empty": "NOTHING CHECKED: no files found. Is the drive mounted?",
    }[verdict(result, accept_metadata)]
    return "\n".join(out + ["", summary])


def to_data(result: Result, accept_metadata: bool) -> dict:
    return {
        "source": str(result.source),
        "verdict": verdict(result, accept_metadata),
        "counts": {s.value: len(result.with_status(s)) for s in Status},
        "files": [
            {
                "path": f.path,
                "size": f.entry.size,
                "status": f.status.value,
                "copy": f.where,
                "same_disk": f.same_disk,
            }
            for f in result.files
        ],
        "ignored": dict(result.ignored),
        "errors": result.errors,
        "warnings": result.warnings,
    }
