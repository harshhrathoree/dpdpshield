"""Removes everything we store about one user."""


def erase_user(connection, user_id):
    """Deletes the user's rows from every table, and returns a receipt.

    We keep a copy of the receipt, without the user ID. Only the app knows whose it is.
    """
    # Consents first. A chat request that is about to start holds on to its consent row
    # (see has_consent), so this line waits for it, and the next line also finds its row.
    consents = connection.execute("DELETE FROM consents WHERE user_id = %s", [user_id])
    calls = connection.execute("DELETE FROM calls WHERE user_id = %s", [user_id])
    receipt_id, erased_at = connection.execute(
        "INSERT INTO receipts (consents, calls) VALUES (%s, %s) RETURNING id, erased_at",
        [consents.rowcount, calls.rowcount],
    ).fetchone()
    return {
        "receipt_id": receipt_id,
        "erased_at": erased_at,
        "erased": {"consents": consents.rowcount, "calls": calls.rowcount},
    }
