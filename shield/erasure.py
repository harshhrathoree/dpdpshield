"""Removes everything we store about one user."""


def erase_user(connection, user_id):
    """Deletes the user's rows from every table, and returns how many there were."""
    # Consents first. A chat request that is about to start holds on to its consent row
    # (see has_consent), so this line waits for it, and the next line also finds its row.
    consents = connection.execute("DELETE FROM consents WHERE user_id = %s", [user_id])
    calls = connection.execute("DELETE FROM calls WHERE user_id = %s", [user_id])
    return {"consents": consents.rowcount, "calls": calls.rowcount}
