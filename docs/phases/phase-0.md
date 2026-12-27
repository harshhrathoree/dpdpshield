# Phase 0: Setup

**Goal:** a small, tested, published project that we can safely build on.

## Files

| File | Why it exists | Added in |
|---|---|---|
| `.gitignore` | Lists files git must never record, such as secrets | 0.1 |
| `DECISIONS.md` | Records each choice, the reason, and what we rejected | 0.1 |
| `docs/TESTING.md` | Records every test, how to repeat it, and the real result | 0.1 |
| `docs/phases/phase-0.md` | This file: explains the files added in this phase | 0.1 |
| `pyproject.toml` | Names the project and lists the libraries it needs, with pytest settings | 0.2 |
| `uv.lock` | Records the exact version of every library. uv writes it; never edit it by hand | 0.2 |
| `.python-version` | Tells uv to use Python 3.12 | 0.2 |

## Subtasks

- [x] 0.1 Git repo, `.gitignore`, Docker check
- [x] 0.2 Python project with uv
- [ ] 0.3 Settings and `GET /health`
- [ ] 0.4 Starter docs and README
- [ ] 0.5 Publish to GitHub

## New terms

- **Repository (repo):** a folder whose history git records.
- **Commit:** a saved snapshot of the project, with a message saying what changed.
- **Docker:** runs programs in isolated boxes called containers, so they behave the same on any computer.
- **Library (package):** code other people wrote that we reuse.
- **Virtual environment (`.venv/`):** a private folder of libraries for this project only, so projects don't disturb each other.
- **Lock file:** the exact list of versions, so every computer installs the same thing.
