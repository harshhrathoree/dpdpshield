# Packs the app into an image: a small Linux with Python, our libraries and our code.
# Build and start it with: docker compose up -d --build --wait

FROM python:3.12.16-slim-trixie

# uv installs the exact library versions from uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

WORKDIR /app

# The libraries first, the code after. Docker repeats only the steps after a change, so
# a new line of code doesn't install everything again.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache --no-python-downloads

COPY shield ./shield

# Without this line the app would run as root, the administrator. "app" can't change the
# code or the libraries, so a break-in can do less harm.
RUN useradd --no-create-home app
USER app

# 0.0.0.0 means "accept connections from outside the container". compose.yaml decides
# who can really reach it.
CMD ["/app/.venv/bin/uvicorn", "shield.main:app", "--host", "0.0.0.0", "--port", "8000"]
