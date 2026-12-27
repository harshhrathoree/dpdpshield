# Phase 0: Setup

Finished on 2026-12-28. The code below is shown as it was at the end of this phase, with its comments left out. Later phases may change it.

## What we achieved

**Goal:** a small, tested, published project that we can safely build on.

- A web server that starts and answers `GET /health`.
- It refuses to start if its secret key is missing or weak.
- 5 automated tests, all passing.
- The same library versions on every computer.
- A public GitHub repo with no secrets in its history.

**Not built yet:** masking, consent, logging and erasure. This phase is only the foundation.

| Subtask | Result |
|---|---|
| 0.1 | Git repo, ignore rules, Docker working |
| 0.2 | Python project with locked library versions |
| 0.3 | Settings, health check, first tests |
| 0.4 | README, architecture, roadmap, working routine |
| 0.5 | Published to GitHub and tested from a fresh download |

## How the files work together

```
.env  -->  config.py  -->  main.py  -->  Uvicorn  -->  your browser
(secret)   (checks it)     (the app)     (web server)   GET /health
```

1. You start Uvicorn, which loads `shield/main.py`.
2. `main.py` asks `config.py` for the settings.
3. `config.py` reads `.env` and checks the key. A bad key stops everything here.
4. The app is ready, and `/health` replies `{"status": "ok"}`.

---

## App code

### `shield/config.py`

**What it does:** reads the app's settings and checks them.

**Why we need it:** secrets must not be written in the code, because the code is public. Keeping all settings in one file also makes them easy to find.

```python
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
```

- `BaseSettings` fills a class with values from environment variables or a file.
- `SettingsConfigDict` holds options for how it does that.
- `Field` adds rules to a value, such as a minimum length.
- `SecretStr` is text that hides itself when printed.

```python
class Settings(BaseSettings):
```

A class is a template that groups related things. This one groups our settings. Writing `BaseSettings` in the brackets gives our class the value-reading ability for free.

```python
    model_config = SettingsConfigDict(
        env_file=".env",
        hide_input_in_errors=True,
    )
```

- `env_file=".env"` says which file to read. If the same setting is also an environment variable, the environment variable wins.
- `hide_input_in_errors=True` keeps a rejected key out of the error message. Errors often end up in log files, where others can read them.

```python
    shield_api_key: SecretStr = Field(min_length=32)
```

- The name `shield_api_key` matches `SHIELD_API_KEY` in `.env` automatically.
- There is no default value, so the setting is required.
- `min_length=32` refuses short keys, including the placeholder `change-me`.

**Without this file:** we would have to write the key in the code, or check it by hand everywhere it is used.

### `shield/main.py`

**What it does:** creates the web app and its addresses.

**Why we need it:** it is the starting point that Uvicorn runs.

```python
from fastapi import FastAPI

from shield.config import Settings
```

The first line brings in the web framework. The second brings in our own class from `config.py`.

```python
settings = Settings()
```

This line reads and checks the settings. It runs as soon as the file loads, so a bad key stops the app at startup and not in the middle of a customer's request.

```python
app = FastAPI(title="DPDP Shield")
```

Creates the app. Uvicorn looks for this name: `shield.main:app` means "the variable `app` in `shield/main.py`". The title appears on the automatic help page at `/docs`.

```python
@app.get("/health")
def health():
    return {"status": "ok"}
```

- `@app.get("/health")` is a decorator, a label that adds behaviour to the function below it. It means "run this when someone visits `/health`".
- FastAPI turns the returned dictionary into JSON, a text format programs use to exchange data.
- Monitoring tools can call this address every few seconds to see whether the app is still running.

---

## Tests

### `tests/conftest.py`

**What it does:** sets a fake key before any test runs.

**Why we need it:** `main.py` won't load without a key. A fake one means the tests work on any computer and never touch your real key. pytest loads a file with this exact name automatically.

```python
os.environ["SHIELD_API_KEY"] = "fake-key-for-tests-only-0123456789"
```

`os.environ` is the list of environment variables. They win over `.env`, so the fake key is always used in tests.

### `tests/test_config.py`

**What it does:** proves that bad settings are refused and keys are never shown.

**Why we need it:** if someone later weakens these rules by accident, a test fails and tells us.

```python
def load_settings():
    return Settings(_env_file=None)
```

A small helper. `_env_file=None` means "ignore the real `.env`", so the result is the same on every computer.

```python
def test_short_key_is_refused_without_printing_it(monkeypatch):
    monkeypatch.setenv("SHIELD_API_KEY", "my-short-secret")
    with pytest.raises(ValidationError) as error:
        load_settings()
    assert "my-short-secret" not in str(error.value)
```

- `monkeypatch` changes an environment variable for this test only, then puts it back.
- `pytest.raises(ValidationError)` means "this must fail with this error, or the test fails".
- `assert` means "this must be true". Here, the key must not appear in the error message.

The other three tests are similar: a good key is accepted, a missing key is refused, and printing the settings hides the key.

### `tests/test_main.py`

**What it does:** checks `/health`.

**Why we need it:** it proves the whole chain works, from settings to app to reply.

```python
client = TestClient(app)
```

`TestClient` sends requests straight to the app, so no real server has to run.

```python
def test_health_says_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

It visits `/health`, then checks the status code (200 means OK) and the reply.

---

## Project setup files

### `pyproject.toml`

**What it does:** names the project and lists the libraries it needs.

**Why we need it:** `uv sync` reads it to install everything with one command.

| Part | Meaning |
|---|---|
| `[project]` | Name, version, and the oldest Python we accept (3.12) |
| `dependencies` | Libraries the running app needs |
| `[dependency-groups]` `dev` | Libraries only developers need |
| `[tool.pytest.ini_options]` | Tells pytest where the tests are, and lets them import `shield` |

| Library | Why we use it |
|---|---|
| `fastapi` | Turns Python functions into web addresses |
| `uvicorn` | The server that receives requests and passes them to FastAPI |
| `pydantic-settings` | Reads and checks settings |
| `pytest` | Finds and runs tests |
| `httpx2` | Sends requests. FastAPI's test client needs it |

### `uv.lock`

The exact version of every library, including the ones our libraries need. uv writes it, so never edit it by hand. Without it, two people could install different versions and get different results.

### `.python-version`

Contains `3.12`. It makes uv use Python 3.12 even if a newer version is installed.

### `.env.example` and `.env`

`.env.example` is a public template with the placeholder `change-me`. `.env` is your private copy with the real key. Git ignores `.env`, so it stays on your computer.

### `.gitignore`

Lists what git must never record. Each line is a pattern, and a `/` at the end means a folder.

| Pattern | Why it is ignored |
|---|---|
| `.env` | Holds real secrets |
| `.memsearch/` | Private notes from coding sessions |
| `.venv/`, `__pycache__/`, `.pytest_cache/` | Python tools can recreate them |
| `.DS_Store` | macOS folder settings, useless to others |

---

## Documents

| File | Why we need it |
|---|---|
| `README.md` | The front page: the problem, the solution, how to run it |
| `docs/ARCHITECTURE.md` | How the parts fit together, and where personal data can be |
| `docs/ROADMAP.md` | What is done and what is next |
| `docs/TESTING.md` | Every test, how to repeat it, and the real result |
| `DECISIONS.md` | Each choice, the reason, and what we rejected |
| `CLAUDE.md` | Our working routine, which Claude Code reads in every session |
| `docs/phases/phase-0.md` | This guide |

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why does the app read its settings at startup and not on the first request?
2. Why do we publish `.env.example` but not `.env`?
3. What does `uv.lock` give us that `pyproject.toml` doesn't?
4. Why do the tests use a fake key?

## New terms

- **Repository (repo):** a folder whose history git records.
- **Commit:** a saved snapshot of the project, with a message saying what changed.
- **Push / clone:** send commits to GitHub / download a repo with its full history.
- **Branch:** a separate line of work, so unfinished changes don't affect `main`.
- **Pull request:** a page on GitHub that shows a branch's changes before they join `main`.
- **Docker:** runs programs in isolated boxes called containers, so they behave the same on any computer.
- **Library (package):** code other people wrote that we reuse.
- **Virtual environment (`.venv/`):** a private folder of libraries for this project only.
- **Environment variable:** a named value given to a program from outside, so secrets stay out of the code.
- **Endpoint:** one address of a web app, such as `GET /health`.
- **Proxy:** a server that sits in the middle and passes messages on, checking or changing them on the way.
- **Failing closed:** when a safety step breaks, stop, instead of carrying on without it.
