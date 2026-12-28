"""pytest runs this file before any test."""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

# Use a fake key, so tests work on any computer and never touch the real one.
# Environment variables win over the .env file.
os.environ["SHIELD_API_KEY"] = "fake-key-for-tests-only-0123456789"
# example.com is reserved for examples, so a test can never reach a real LLM.
os.environ["LLM_BASE_URL"] = "https://llm.example.com/v1"
os.environ["LLM_API_KEY"] = "fake-llm-key"
os.environ["LLM_MODEL"] = "fake-model"
# The test database in compose.yaml, never the real one.
os.environ["POSTGRES_PASSWORD"] = "fake-password-for-tests"
os.environ["POSTGRES_HOST"] = "127.0.0.1"
os.environ["POSTGRES_PORT"] = "5436"


from demo import main as demo  # noqa: E402  (the settings above must come first)
from shield import main  # noqa: E402


@pytest.fixture(scope="session")
def running_app():
    """Starts the demo, and the proxy with it, once for all tests. Stops them at the end."""
    try:
        with psycopg.connect(**main.pool.kwargs):
            pass
    except psycopg.OperationalError:
        pytest.fail("Start the test database: docker compose up -d --wait postgres-test", False)
    with TestClient(demo.app):
        yield


@pytest.fixture
def database(running_app):
    """A connection to the test database, with empty tables. Needs postgres-test to run."""
    with psycopg.connect(**main.pool.kwargs, autocommit=True) as connection:
        connection.execute("TRUNCATE consents, calls, receipts, demo_sends")
        yield connection
