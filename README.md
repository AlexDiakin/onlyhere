# onlyhere

**Before you format that SD card, wipe that old drive or delete that "Backup (2)" folder:
which of these files exist nowhere else?**

`onlyhere` compares a folder against the places where its copies should be and tells you
what you would lose. Files are matched by content, so renamed, moved and reorganised copies
are found. It never deletes or changes anything.

```console
$ onlyhere /media/sdcard --in ~/Pictures --in /mnt/nas/photos
Checked 9 files (87.3 MB) in /media/sdcard

       3  have an identical copy (8.6 MB)
       1  same picture, different metadata (2.4 MB)
       5  exist only here (76.3 MB)

Only here:
  DCIM/101CANON/  all 4 files, 76.3 MB
  notes.txt  570 B

Same picture, different metadata (dates or location may differ):
  DCIM/100CANON/IMG_0004.JPG  ~  /media/Pictures/2024/export/IMG_0004-web.jpg

Note: 4 files have their copy on the same disk as the source. Formatting that disk would destroy both.

NOT SAFE: 6 files would be lost, wholly or partly.
```

That is real output from the tool; only the paths were shortened. The exit code is `1`, so
scripts can stop before anything is erased.

## Install

Requires Python 3.10 or newer. There are no other dependencies. `onlyhere` is not on PyPI
yet; install it straight from GitHub:

```bash
pipx install git+https://github.com/AlexDiakin/onlyhere
```

or run it once without installing:

```bash
uvx --from git+https://github.com/AlexDiakin/onlyhere onlyhere --help
```

## Use

```bash
onlyhere SOURCE --in LIBRARY [--in LIBRARY ...]
```

`SOURCE` is the file or folder you are about to wipe. Each `--in` is a folder that is supposed
to hold copies: a photo library, a NAS share, an external backup drive.

| Option | What it does |
|--------|--------------|
| `--copy-to FOLDER` | Copy the files that would be lost into `FOLDER`. Never overwrites; every copy is read back and compared |
| `--accept-metadata` | Treat pictures that differ only in metadata as preserved |
| `--no-archives` | Do not look inside zip and tar files |
| `--include-system` | Also check clutter such as `.DS_Store` and `Thumbs.db` |
| `--all` | List every file instead of folding fully missing folders |
| `--json` | Machine-readable output |

Rescue what is missing, then check again:

```bash
onlyhere /media/sdcard --in ~/Pictures --copy-to ~/Pictures/from-sdcard
onlyhere /media/sdcard --in ~/Pictures        # now exits 0
```

In a script:

```bash
onlyhere /media/sdcard --in ~/Pictures && echo "everything is somewhere else"
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Every checked file also exists in a library |
| `1` | At least one file does not |
| `2` | Could not check: bad arguments, unreadable files or folders, a failed copy, or nothing to check (an unmounted card looks like an empty folder) |

## What counts as a copy

- **Identical bytes**, under any name, in any folder of any `--in` library.
- **Inside archives**: zip, tar, tar.gz, tgz, tar.bz2 and tar.xz files in the libraries are
  searched without extracting anything. Damaged or encrypted archives produce a warning.
- **JPEG and PNG pictures whose metadata differs** (EXIF, comments, colour profile, text
  chunks) are reported separately, because the capture date or location may exist only in
  your copy. A picture that was resized, rotated or re-compressed counts as a different file.
  Anything appended after the image data, such as the video in a phone "motion photo", is
  part of the comparison.

A file is never its own copy. Hard links to source files and symlinks do not count. A
library folder that lies inside the source (or is the source) is refused, because wiping the
source would destroy it too. A source that lies inside a library is fine: its own files are
skipped, so `onlyhere ~/Pictures/old --in ~/Pictures` asks whether the rest of `~/Pictures`
holds copies of `old`.

Not checked, and counted in the report: system clutter (`.DS_Store`, `Thumbs.db`,
`desktop.ini`, `._*` files, a few system folders), empty files, symlinks and special files.

## Limits

- It proves that the *content* exists elsewhere. It does not prove that the library or
  backup is healthy or restorable.
- If the source and a library are the same storage reached through two different mounts
  (for example a network share mounted twice), they can look like two separate places.
- Library files or folders that cannot be read are reported as warnings and are not searched.
  They cannot make the answer look better than it is, but a file may be reported missing that
  exists there.
- If copies sit on the same disk as the source, `onlyhere` says so: deleting a folder is
  fine then, formatting the disk is not.
- Symlinks are not followed, on either side.
- Whole files only: a file that was edited, truncated or converted counts as different.
- Files that might match (same size) are read in full, with no cache between runs. A big
  library on a slow disk takes a while.
- Files that change while the check is running may give a stale answer.
- Developed on Linux. The test suite also runs on Windows and macOS in CI.

You make the final call to wipe. Treat `NOT SAFE` as a stop sign; treat `OK` as "nothing was
found missing", not as a guarantee.

## How it differs from duplicate finders

Tools such as `czkawka`, `rmlint` and `fclones` answer "what is duplicated?". `onlyhere`
answers the opposite question, "what is not duplicated anywhere else?", and adds the checks
that matter before an erase: archives, edited metadata, same-disk warnings, and an exit code
that is never `0` when a file in the source could not be read.

## Development

```bash
git clone https://github.com/AlexDiakin/onlyhere
cd onlyhere
python3 -m unittest
```

The tests use only the standard library. See [CONTRIBUTING.md](CONTRIBUTING.md). Design
notes: [PLAN.md](PLAN.md) and [DECISIONS.md](DECISIONS.md).

## Licence

[MIT](LICENSE)
