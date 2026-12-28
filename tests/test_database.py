"""Checks the connection and the tables, with the test database from compose.yaml."""

from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from shield.config import Settings
from shield.database import create_tables, make_pool


@pytest.fixture
def pool(running_app):
    with make_pool(Settings(_env_file=None)) as pool:
        yield pool


def test_tables_can_be_created_again_and_again(pool):
    # The app does this at every start, and two copies may start at the same moment.
    with ThreadPoolExecutor(4) as threads:
        list(threads.map(create_tables, [pool] * 8))
    with pool.connection() as connection:
        rows = connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    assert sorted(rows) == [("calls",), ("consents",), ("demo_sends",), ("receipts",)]


def test_slow_query_is_stopped(pool):
    with pool.connection() as connection:
        assert connection.execute("SHOW statement_timeout").fetchone() == ("5s",)
        connection.execute("SET statement_timeout = 50")  # so the test doesn't take 5 seconds
        with pytest.raises(psycopg.OperationalError):
            connection.execute("SELECT pg_sleep(5)")


def test_dead_connection_is_replaced(pool):
    with pool.connection() as connection:
        dead = connection.info.backend_pid
    # Postgres closes the connection, as it does when it restarts.
    with psycopg.connect(**pool.kwargs) as other:
        other.execute("SELECT pg_terminate_backend(%s, 1000)", [dead])
    with pool.connection() as connection:
        assert connection.info.backend_pid != dead
        assert connection.execute("SELECT 1").fetchone() == (1,)


def test_password_is_not_shown_when_the_pool_is_printed(pool):
    assert "fake-password-for-tests" not in repr(pool)


def test_user_and_database_can_be_chosen(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "someone")
    monkeypatch.setenv("POSTGRES_DATABASE", "somewhere")
    kwargs = make_pool(Settings(_env_file=None)).kwargs
    assert (kwargs["user"], kwargs["dbname"]) == ("someone", "somewhere")


def test_encryption_is_never_skipped(monkeypatch, running_app):
    # The test database can't encrypt. We must refuse it, not continue without encryption.
    monkeypatch.setenv("POSTGRES_ENCRYPTED", "true")
    kwargs = make_pool(Settings(_env_file=None)).kwargs
    assert kwargs["sslmode"] == "verify-full"
    with pytest.raises(psycopg.OperationalError, match="SSL"):
        psycopg.connect(**kwargs)
