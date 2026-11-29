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
| 11 | Temporary local git identity until the owner's is known | No `user.name` / `user.email` configured; commits are re-authored before publishing |
