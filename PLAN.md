# Plan

## Goal

Answer one question before you wipe a card, a drive or an old folder:
**which of these files exist nowhere else?**

```
onlyhere SOURCE --in LIBRARY [--in LIBRARY ...]
```

## Version 1.0

- Match files by content (SHA-256), ignoring names and folder layout.
- Only hash what can possibly match (size prefilter).
- Recognise JPEG and PNG pictures whose metadata changed but whose image data did not.
- Look inside zip and tar archives in the libraries.
- Readable report that collapses whole missing folders, plus `--json`.
- `--copy-to DIR` rescues the missing files, never overwriting, verifying each copy.
- Exit codes safe for scripts: 0 everything is elsewhere, 1 something is not, 2 could not check.
- Read-only towards SOURCE and libraries. No dependencies.

## Not in 1.0

- Deleting or moving anything.
- Perceptual matching (resized or re-compressed pictures count as different).
- HEIC, RAW or video metadata handling.
- Cloud storage APIs, a GUI, a persistent hash cache, parallel hashing.

## Stack

Python 3.10+, standard library only. `unittest` for tests. GitHub Actions for CI.

## Layout

```
src/onlyhere/
  scan.py      walk folders safely
  matching.py  decide where each source file also exists
  media.py     metadata-independent picture fingerprints
  archives.py  look inside zip and tar files
  copying.py   rescue missing files
  report.py    text and JSON output
  cli.py       arguments and exit codes
tests/
```
