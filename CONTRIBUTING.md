# Contributing

Bug reports and pull requests are welcome.

## Ground rules

- **The tool must stay read-only** towards the source and the libraries. The only thing it
  may write is the `--copy-to` folder, and it must never overwrite there.
- **When in doubt, report "not safe".** A false "everything is elsewhere" can lose someone's
  data; a false "missing" only costs a second look. Every new matching rule needs a test for
  the case where it is wrong.
- **No runtime dependencies.** Python 3.10+ and the standard library only.

## Setup

```bash
git clone https://github.com/AlexDiakin/onlyhere
cd onlyhere
python3 -m unittest
```

Write the test first and make sure it fails for the right reason. Tests live in `tests/`,
one file per module.

Please run the suite on a platform other than your own if you touch file handling: paths,
links and permissions behave differently on Windows and macOS.
