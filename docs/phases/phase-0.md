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
| `shield/config.py` | Reads and checks the settings, in one place | 0.3 |
| `.env.example` | Public template of the settings, with placeholder values | 0.3 |
| `.env` | Your real settings. Stays on your computer; git ignores it | 0.3 |
| `shield/main.py` | Creates the web app and its addresses | 0.3 |
| `tests/conftest.py` | Runs before the tests and sets a fake key | 0.3 |
| `tests/test_config.py` | Tests for `config.py` | 0.3 |
| `tests/test_main.py` | Tests for `main.py` | 0.3 |
| `README.md` | The front page: the problem, the solution, how to run it | 0.4 |
| `docs/ARCHITECTURE.md` | How the parts fit together, and where personal data can be | 0.4 |
| `docs/ROADMAP.md` | Every phase and subtask, with tick boxes | 0.4 |
| `CLAUDE.md` | Our working routine, which Claude Code reads in every session | 0.4 |

## Subtasks

- [x] 0.1 Git repo, `.gitignore`, Docker check
- [x] 0.2 Python project with uv
- [x] 0.3 Settings and `GET /health`
- [x] 0.4 Starter docs and README
- [x] 0.5 Publish to GitHub

**Phase 0 finished on 2026-12-28.**

## New terms

- **Repository (repo):** a folder whose history git records.
- **Commit:** a saved snapshot of the project, with a message saying what changed.
- **Docker:** runs programs in isolated boxes called containers, so they behave the same on any computer.
- **Library (package):** code other people wrote that we reuse.
- **Virtual environment (`.venv/`):** a private folder of libraries for this project only, so projects don't disturb each other.
- **Lock file:** the exact list of versions, so every computer installs the same thing.
- **Environment variable:** a named value given to a program from outside, so secrets stay out of the code.
- **Endpoint:** one address of a web app, such as `GET /health`.
- **Status code:** a number that says how a request went. 200 means OK, 404 means not found.
- **Proxy:** a server that sits in the middle and passes messages on, checking or changing them on the way.
- **Failing closed:** when a safety step breaks, stop, instead of carrying on without it.
- **Push:** send commits from your computer to GitHub.
- **Clone:** download a repo with its full history.
- **Branch:** a separate line of work, so unfinished changes don't affect `main`.
- **Pull request:** a page on GitHub that shows a branch's changes before they join `main`.
