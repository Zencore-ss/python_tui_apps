# DocForge

DocForge is a read-only audit agent that keeps documentation synchronized with
the implementation. It scans one or more repositories and reports where docs
have drifted from the code:

- **README accuracy** — every local file path referenced in the root README
  must exist, and every declared `[project.scripts]` entry point must resolve
  to a real module and function.
- **Stale references** — Markdown files (docs, READMEs, changelogs) must not
  link or reference files that no longer exist. `archives/` and hidden
  directories are skipped unless `--include-archives` is given.
- **Man page coverage** — every console entry point declared in
  `pyproject.toml` must have a matching man page under `man/`, and that man
  page must document each long option (`--...`) the CLI actually accepts.

The agent never modifies the target repository. It prints findings grouped by
check and exits with status 1 when any finding is reported, so it can gate CI.

## Requirements

Python 3.11+. Standard library only; no third-party dependencies, so it runs
on desktop Linux and Termux unchanged.

## Run

```sh
python doc_forge.py check /path/to/repo
python doc_forge.py check /path/to/repo /path/to/other-repo
```

After `pip install .` the same commands are available as `doc-forge`.

## Commands

| Command | Scope |
|---|---|
| `check` | all checks (default) |
| `readme` | root README accuracy only |
| `stale` | stale Markdown references only |
| `man` | man page coverage only |

## Options

- `--json` — emit machine-readable JSON instead of text.
- `--include-archives` — also scan `archives/` directories.

## Exit status

- `0` — no findings.
- `1` — at least one finding (or an invalid path was given).

## Man page

`man/doc-forge.1` documents the installed command; view it with
`man --local-file man/doc-forge.1` or after installation with `man doc-forge`.
