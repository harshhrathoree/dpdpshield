"""Connects to Postgres and creates the tables."""

from pathlib import Path

from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")


def make_pool(settings):
    """Prepares the connection pool: a few open connections that all requests share.

    Nothing connects until pool.open() is called.
    """
    return ConnectionPool(
        kwargs={
            "host": settings.postgres_host,
            "port": settings.postgres_port,
            "user": "shield",
            "dbname": "shield",
            "password": settings.postgres_password.get_secret_value(),
            # Give up instead of keeping a user waiting: after 5 seconds without a
            # connection, and after 5 seconds (in milliseconds) without an answer.
            "connect_timeout": 5,
            "options": "-c statement_timeout=5000",
        },
        min_size=1,
        max_size=10,
        # How many seconds a request waits for a free connection.
        timeout=5,
        # Test a connection before using it. After Postgres restarts, the old ones are dead.
        check=ConnectionPool.check_connection,
        open=False,
    )


def create_tables(pool):
    """Creates the tables if they don't exist yet."""
    with pool.connection() as connection:
        connection.execute(SCHEMA.read_text())
