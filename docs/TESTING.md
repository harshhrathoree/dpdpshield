# Testing log

What we tested, how to repeat it, and what really happened.

## 0.1 Git ignore rules (2026-12-28): PASSED

**Why:** a secret pushed to a public repo must be treated as leaked.

```bash
git check-ignore -v .env .memsearch/x .venv/x shield/__pycache__/x .pytest_cache/x .DS_Store
git check-ignore -v .env.example README.md
```

- **Expected:** the first command prints one rule per path. The second prints nothing, because those files should be published.
- **Result:** the first printed all 6 rules. The second printed nothing (exit code 1, meaning "not ignored").

## 0.1 Docker engine (2026-12-28): PASSED on the second try

**Why:** Postgres will run inside Docker.

```bash
docker version
docker run --rm hello-world
```

- **Expected:** `docker version` shows a "Server" section, and the second command prints "Hello from Docker!".
- **First try, failed:** Docker Desktop 4.77.0 was open, but gave no answer within 10 seconds.
- **Fix:** removed the app, kept its data folder, and installed Docker Desktop 4.103.0.
- **Second try, passed:** engine 29.10.2 answered, and `hello-world` printed "Hello from Docker!".
- **If it freezes again:** check free disk space first. The disk was 98% full at the time. That may have been the cause, but we did not prove it.
