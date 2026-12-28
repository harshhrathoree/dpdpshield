"""Keeps the demo within the free plan of the LLM, and deletes old rows."""

# Groq's free plan allows 100 requests a day. We stay a little below it.
SENDS_A_DAY = 90
SENDS_A_VISITOR = 5


def create_table(connection):
    """One row for each day, with a number and nothing else. No visitor is named here.

    The number can't live in memory: the host may run several copies of the demo.
    """
    connection.execute(
        """
        SELECT pg_advisory_xact_lock(4203);
        CREATE TABLE IF NOT EXISTS demo_sends (
            day   date PRIMARY KEY,
            sends integer NOT NULL
        )
        """
    )


def take_turn(connection, visitor, purpose):
    """Counts one more send. Returns None, or the reason why it isn't allowed."""
    [sent] = connection.execute(
        """
        SELECT count(*) FROM calls
        WHERE user_id = %s AND purpose = %s AND created_at > now() - interval '1 day'
        """,
        [visitor, purpose],
    ).fetchone()
    if sent >= SENDS_A_VISITOR:
        return f"You can send {SENDS_A_VISITOR} messages a day"

    # One single command, so two visitors can't both take the last turn.
    row = connection.execute(
        """
        INSERT INTO demo_sends (day, sends) VALUES (current_date, 1)
        ON CONFLICT (day) DO UPDATE SET sends = demo_sends.sends + 1
        WHERE demo_sends.sends < %s
        RETURNING sends
        """,
        [SENDS_A_DAY],
    ).fetchone()
    if row is None:
        return "The demo has reached its limit for today"
    return None


def delete_old_rows(connection, purpose):
    """Deletes the demo's rows after one day. Rows with another purpose are not ours."""
    connection.execute(
        "DELETE FROM consents WHERE purpose = %s AND given_at < now() - interval '1 day'",
        [purpose],
    )
    connection.execute(
        "DELETE FROM calls WHERE purpose = %s AND created_at < now() - interval '1 day'",
        [purpose],
    )
