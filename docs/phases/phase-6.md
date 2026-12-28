# Phase 6: Final score and release

Finished on 2026-12-28. The files below are shown as they were at the end of this phase, with their comments left out.

## What we achieved

**Goal:** an honest final score, and a project that anyone can start with one command.

- **The exam:** 360 messages that the detector had never been tuned on. The target was 97% recall on Aadhaar, PAN and UPI. We reached at least 98% for all three, in both language groups.
- **A real weakness:** 13 of 63 bank account numbers leaked.
- **One command** starts the app and its database. Nobody has to install Python.
- **GitHub runs all tests** after every push.
- 528 automated tests, all passing, here and on GitHub.

**What this project still can't do**

- Find an account number without a clue word such as "account" close by.
- Find names, addresses, emails or card numbers.
- Stream replies, or use tools.
- Keep data for one year, which India's rules will ask for from about May 2027 (decision 68).
- Tell apps apart: all of them share one key.

| Subtask | Result |
|---|---|
| 6.1 | The exam, run once, with rules written down before |
| 6.2 | The reason for every miss |
| 6.3 | `Dockerfile`, and the app in `compose.yaml` |
| 6.4 | Tests on GitHub after every push |
| 6.5 | The final README |

## The exam

| Type | Found (recall) | Leaked |
|---|---|---|
| Aadhaar | 60 of 61 | 0 |
| PAN | 62 of 63 | 0 |
| Phone | 65 of 65 | 0 |
| UPI | 61 of 61 | 0 |
| Bank account | 49 of 63 | 13 |
| IFSC | 62 of 62 | 0 |

These are all languages together. `docs/TESTING.md` has every table, under 6.1, and every miss, under 6.2.

**Why can something be missed but not leaked?** One PAN was labelled `[IFSC_1]`. That is the wrong label, so it doesn't count as found. But no digit of it was visible.

**Three things that keep the score honest**

1. **We wrote the rules first.** Which detector, which target, and what counts as reached were committed before the exam ran.
2. **We ran it on messages from two authors.** The AI wrote the detector and 290 messages. The owner wrote 70. In the AI's messages we found 88.5% of the accounts, and in the owner's only 27.3%. Without the second author, we would have believed the better number.
3. **We didn't repair the detector afterwards.** These messages are no longer new. A better detector needs a new exam.

**How sure are we?** With about 60 values of each type, one lucky or unlucky message changes the score by almost 2%. For Aadhaar, the true recall is probably between 91% and 100%.

---

## `eval/score.py`: what is new (6.1)

```python
def find_problems(messages):
    problems = []
    for message in messages:
        matches = find_pii(message["text"])
        for answer in message["answers"]:
            if answer not in matches:
                kind = "wrong label" if is_hidden(answer, matches) else "LEAK"
                problems.append((message["id"], kind, answer["type"], answer["value"]))
        for match in matches:
            if match not in message["answers"]:
                problems.append((message["id"], "false match", match["type"], match["value"]))
    return problems


def group_messages(path):
    messages = load_messages(path)
    with open(path, encoding="utf-8") as file:
        rows = [json.loads(line) for line in file]
    authors = {row["id"]: row.get("author") for row in rows}
    return {
        "Hinglish and Hindi": [m for m in messages if m["lang"] != "english"],
        "English": [m for m in messages if m["lang"] == "english"],
        "Only Hinglish": [m for m in messages if m["lang"] == "hinglish"],
        "Only Hindi": [m for m in messages if m["lang"] == "hindi"],
        "Written by the AI": [m for m in messages if authors[m["id"]] == "ai"],
        "Written by the owner": [m for m in messages if authors[m["id"]] == "owner"],
    }
```

- `find_problems` lists every value that leaked or got a wrong label, and every match that shouldn't be there.
- `group_messages` splits the messages by language, and by author.
- The author isn't part of a loaded message, because that would change the exam's fingerprint. So we read it from the file separately.

---

## `Dockerfile` (6.3)

**What it does:** a recipe that packs the app into an image.

```dockerfile
FROM python:3.12.16-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache --no-python-downloads

COPY shield ./shield

RUN useradd --no-create-home app
USER app

CMD ["/app/.venv/bin/uvicorn", "shield.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- `FROM` starts with a small Linux that already has Python.
- `COPY --from=...` takes the program uv from its own official image.
- `uv sync --locked --no-dev` installs exactly the versions in `uv.lock`, without pytest.
- **Why libraries first, code after:** Docker remembers each step. If only the code changes, it doesn't install the libraries again.
- `USER app` makes the app run as a normal user. If someone breaks in, they can't change the code.
- `CMD` is what runs when the container starts.

## `.dockerignore` (6.3)

**What it does:** decides what may go into the image.

```text
*
!pyproject.toml
!uv.lock
!shield
**/__pycache__
```

- `*` leaves everything out, and each line with `!` lets one thing in. A new secret file stays outside, even if nobody thinks of it.

## `compose.yaml`: what is new (6.3)

```yaml
  app:
    build: .
    env_file: .env
    environment:
      POSTGRES_HOST: postgres
      POSTGRES_PORT: 5432
    ports:
      - 127.0.0.1:8000:8000
    depends_on:
      postgres:
        condition: service_healthy
    healthcheck:
      test: [CMD, python, -c, "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready')"]
      interval: 30s
      timeout: 8s
      retries: 3
      start_period: 15s
      start_interval: 1s
```

- `env_file` gives the settings to the app when it starts. They are not stored in the image.
- `POSTGRES_HOST: postgres` is the name of the other container. Inside Docker, containers find each other by name.
- `127.0.0.1:8000:8000` means that only this computer can reach the app.
- `depends_on` with `service_healthy` starts the app only when the database is ready.
- `healthcheck` asks `/ready`, which we built in Phase 4.

---

## `.github/workflows/tests.yml` (6.4)

**What it does:** tells GitHub to run the tests on a fresh computer after every push.

```yaml
name: Tests

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  tests:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
        with:
          version: "0.14.0"
          checksum: 5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9
          require-checksums: true
      - run: cp .env.example .env
      - run: docker compose up -d --wait postgres-test
      - run: uv run --locked pytest
      - run: docker compose build app
```

- `permissions: contents: read` means that this job may read the code and change nothing.
- **Why the long numbers after `@`:** an action is a program written by someone else. The long number is one exact version, which can't be swapped later.
- `checksum` is the fingerprint of the uv program. The first run on GitHub failed without it, because the action didn't know this version yet. We added the official fingerprint and kept the check switched on.
- The `.env` here has only placeholders. No real key is on GitHub, and the tests never call a real LLM.
- The last step builds the image, so a broken `Dockerfile` is noticed too.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. The practice score was 100%. Why did we need the exam?
2. What is the difference between recall, precision and "hidden"?
3. Why didn't we fix the account numbers right after the exam?
4. Why was it useful that a person wrote some of the messages?
5. What is the difference between an image and a container?
6. Why does `.dockerignore` start with `*`?
7. Why does the app in the container not run as root?
8. What does GitHub do after each push, and why isn't it enough to run the tests on your own computer?

## New terms

- **Overfitting:** doing well on known examples, but worse on new ones.
- **Confidence interval:** the range in which the true value probably lies. Fewer examples make it wider.
- **Dockerfile:** the recipe for an image.
- **Layer:** the result of one step of that recipe. Docker reuses it if nothing changed.
- **root:** the administrator of a Linux system, who may do anything.
- **Allowlist:** a list of what is allowed. Everything else is refused.
- **CI (continuous integration):** running the tests automatically after every change.
- **GitHub Actions:** GitHub's service for that. A **workflow** is the file that says what to run.
- **Checksum:** a fingerprint of a file, which shows whether it is the real one.
