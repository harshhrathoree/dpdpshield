"""Records every chat request: who, why, when, and how it ended. Never what was said."""

from collections import Counter

from psycopg.types.json import Jsonb


def log_call(connection, user_id, purpose, status, values=()):
    """Saves one request and returns its number.

    values: the dictionary from mask(). We save only how many there are of each type.
    """
    # "[PAN_1]" becomes "PAN".
    pii_counts = Counter(label.strip("[]").split("_")[0] for label in values)
    row = connection.execute(
        """
        INSERT INTO calls (user_id, purpose, status, pii_counts) VALUES (%s, %s, %s, %s)
        RETURNING id
        """,
        [user_id, purpose, status, Jsonb(pii_counts)],
    ).fetchone()
    return row[0]


def finish_call(connection, call_id, status):
    """Notes how the call ended: "answered" or "llm_failed"."""
    connection.execute("UPDATE calls SET status = %s WHERE id = %s", [status, call_id])
