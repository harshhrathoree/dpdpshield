"""Remembers which user agreed to which purpose.

We record what the app tells us. Asking the user is the app's job.
"""


def give_consent(connection, user_id, purpose):
    """Saves that the user agrees. Doing it twice changes nothing."""
    connection.execute(
        """
        INSERT INTO consents (user_id, purpose) VALUES (%s, %s)
        ON CONFLICT (user_id, purpose) WHERE withdrawn_at IS NULL DO NOTHING
        """,
        [user_id, purpose],
    )


def withdraw_consent(connection, user_id, purpose):
    """Ends the user's consent. If there was none, nothing changes."""
    connection.execute(
        """
        UPDATE consents SET withdrawn_at = now()
        WHERE user_id = %s AND purpose = %s AND withdrawn_at IS NULL
        """,
        [user_id, purpose],
    )


def has_consent(connection, user_id, purpose):
    """Says whether this user agrees to this purpose right now.

    FOR SHARE keeps the row as it is until our "with" block ends: withdrawing or erasing
    has to wait. Other chat requests don't.
    """
    row = connection.execute(
        """
        SELECT 1 FROM consents
        WHERE user_id = %s AND purpose = %s AND withdrawn_at IS NULL
        FOR SHARE
        """,
        [user_id, purpose],
    ).fetchone()
    return row is not None
