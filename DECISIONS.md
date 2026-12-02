# Decisions

| # | Decision | Why |
|---|----------|-----|
| 1 | Build `onlyhere`, a "what would I lose" checker | Everyday problem, finishable as a complete 1.0; popular deduplicators answer a different question |
| 2 | Python 3.10+, standard library only | Installs with one `pipx` command, nothing to audit besides this code |
| 3 | `unittest`, not pytest | Tests run with no installation of test tools |
| 4 | Never delete or modify user files | A tool trusted before wiping data must not be able to destroy it |
| 5 | When in doubt, report "not safe" | A false "safe" loses data; a false "missing" costs a second look |
| 6 | Pictures with only metadata differences are not "safe" by default | Capture date or GPS may exist only in the source copy; `--accept-metadata` opts out |
| 7 | A file never counts as its own copy (compared by device and inode) | Covers hard links, bind mounts and a source nested inside a library |
| 8 | Symlinks are not followed | A link in a library pointing back to the source would fake a backup |
| 9 | Repository docs are in English | Public portfolio repository |
| 10 | One short PLAN.md instead of a long design spec | The owner asked for a short plan and approval only at checkpoints |
| 11 | Commits are authored as the GitHub account's name with its noreply address | No git identity was configured; the noreply address keeps the real email out of public history |
| 12 | Skip `.DS_Store`, `Thumbs.db`, `desktop.ini`, `._*` and system folders by default, and say how many | They would fill every report with noise; `--include-system` checks them |
| 13 | Picture matching hashes the compressed image data and everything after it | No decoding and no dependencies; motion-photo videos appended to a picture are never dropped |
| 14 | An empty source exits 2, not 0 | An unmounted card looks like an empty folder |
| 15 | A closed output pipe keeps the verdict's exit code; any other write failure exits 2 | `onlyhere ... \| head` must still be usable in scripts |
| 16 | Same storage mounted twice is a documented limitation, not detected | Two network mounts report different device numbers; there is no portable way to tell |
| 17 | Keep `onlyhere` and finish it (owner's choice), instead of switching ideas or widening it | Code is done and verified; broader scope has unproven demand |
| 18 | MIT licence, copyright "onlyhere contributors" | Works without knowing the owner's legal name |
| 19 | CI runs the tests on Linux, Windows and macOS with Python 3.10 to 3.14 | The tool touches the filesystem, where platforms differ most |
| 20 | README states limits plainly and shows real output | Honest description; no invented numbers or promises |
| 21 | Strix could not run (no LLM model configured), so the audit used the `security-review` and `code-review` skills plus fuzz tests | An LLM key must come from the owner |
