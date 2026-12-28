# Phase 5: One-call erasure

Finished on 2026-12-28. The code below is shown as it was at the end of this phase, with its comments left out. Later phases may change it.

## What we achieved

**Goal:** one call removes everything we store about one user, and gives a receipt.

- `DELETE /users` removes all consents and all calls of a user. It removes everything or nothing.
- The answer is a receipt: a random number, the time, and how many rows were deleted.
- We keep a copy of the receipt, without the user ID.
- If a user is erased while we are masking their message, the LLM is no longer called. Before this phase it was.
- 526 automated tests, all passing.

**Limits, and what is not built:**

- **A one-year rule is coming.** From about May 2027, India's DPDP Rules ask companies to keep personal data and logs for at least one year, even if the user deletes their account. We erase at once. Anyone who wants to use this for real people must ask a lawyer first. Decision 68 has the details.
- **We erase only what we store.** The app's own data, and whatever the LLM company keeps of the masked messages, are not ours to delete.
- **The app must stop sending first.** A request that arrives after the erasure is refused, but the refusal is recorded with the user ID.
- **Postgres's raw files** still contain the ID for a while. See "Deleted, but still on the disk" below.
- Old rows are never deleted by themselves. The one-year rule also says that data must be erased afterwards.

| Subtask | Result |
|---|---|
| 5.1 | We read the law itself, and wrote down where it may conflict with this feature |
| 5.2 | `DELETE /users`, and a closed gap in the chat request |
| 5.3 | A receipt for each erasure |
| 5.4 | Proof that the user is gone, also during heavy traffic |

## How the files work together

```
app  -->  main.py: erase()  -->  erasure.py  -->  Postgres:  consents   rows deleted
                                                             calls      rows deleted
                                                             receipts   one row added
```

All three happen in one transaction. If one fails, none of them happens.

## Try it

The server must be running. This erases the user from the README's example:

```bash
curl -s -X DELETE localhost:8000/users \
  -H "Authorization: Bearer $(grep '^SHIELD_API_KEY=' .env | cut -d= -f2-)" \
  -H "X-User-Id: demo-user"
```

---

## `shield/erasure.py` (5.2 and 5.3)

**What it does:** deletes the user's rows and writes the receipt.

```python
def erase_user(connection, user_id):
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
```

- `DELETE ... WHERE user_id = %s` removes only rows with exactly this ID.
- `rowcount` says how many rows were deleted.
- **Why consents first:** a chat request that is just starting holds on to its consent row. So the first line waits for it, and the second line then finds the row that this request has saved.
- `RETURNING id, erased_at` gives back what Postgres filled in by itself: the random number and the time.

---

## `shield/schema.sql`: what is new

```sql
CREATE INDEX IF NOT EXISTS calls_of_user ON calls (user_id);

CREATE TABLE IF NOT EXISTS receipts (
    id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    erased_at timestamptz NOT NULL DEFAULT now(),
    consents  integer NOT NULL,
    calls     integer NOT NULL
);
```

- The index helps to find all calls of one user. In a table with 2 million rows, erasing took 235 ms without it and 1 ms with it.
- `gen_random_uuid()` makes a random number that nobody can guess.
- **The most important part is what isn't there:** no user ID. A list of erased users would mean that they aren't gone.

---

## `shield/consent.py`: one new line

```python
def has_consent(connection, user_id, purpose):
    row = connection.execute(
        """
        SELECT 1 FROM consents
        WHERE user_id = %s AND purpose = %s AND withdrawn_at IS NULL
        FOR SHARE
        """,
        [user_id, purpose],
    ).fetchone()
    return row is not None
```

- `FOR SHARE` puts a lock on the row we have just read. Until our transaction ends, nobody can change or delete that row. Other chat requests can still read it.

---

## `shield/main.py`: what is new

### Erasing

```python
@app.delete("/users", dependencies=[Depends(check_api_key)])
def erase(user_id: UserId):
    with pool.connection() as connection:
        receipt = erase_user(connection, user_id)
    return receipt
```

- The receipt is returned after the `with` block. At that moment the deletion is final, so we never promise something that could still fail.
- Erasing a user we don't know is not an error. The app may repeat the call if our first answer got lost.

### Asking for consent twice

```python
NO_CONSENT = "This user has not agreed to this purpose"


def check_consent(connection, user_id, purpose):
    allowed = has_consent(connection, user_id, purpose)
    if not allowed:
        log_call(connection, user_id, purpose, "no_consent")
    return allowed
```

This is the middle of `chat_completions`:

```python
    with pool.connection() as connection:
        allowed = check_consent(connection, user_id, purpose)
        if allowed:
            call_id = log_call(connection, user_id, purpose, "started", values)
    if not allowed:
        raise HTTPException(403, NO_CONSENT)
```

What could go wrong before:

| Moment | Chat request | Erasure |
|---|---|---|
| 1 | Does the user agree? Yes | |
| 2 | Masks the message | |
| 3 | | Deletes everything |
| 4 | Saves a new row and calls the LLM | |

This is called a **race condition**: the result depends on who is faster. Now the request asks again at moment 4. The second question and the new row belong to one transaction, and the lock keeps an erasure from slipping in between.

---

## Deleted, but still on the disk

`DELETE` marks rows as gone, and no query can find them any more. But the bytes stay in Postgres's files until something overwrites them. There are two places:

- **The table files.** `VACUUM FULL` writes them again without the deleted rows. Nobody can use the table while it runs, so choose a quiet moment:

  ```bash
  docker compose exec postgres psql -U shield -c "VACUUM FULL consents" -c "VACUUM FULL calls"
  ```

- **The journal (WAL).** Postgres writes every change here first, so that it can recover after a crash. It overwrites old parts by itself while new data comes in. In our test, the ID was gone from there only after a lot more writing.

Backups would be a third place. We don't make any.

---

## The tests

### `tests/test_erasure.py`

Only this user is erased, nothing is half erased, and the receipt matches our copy. Four tests erase a user, or withdraw consent, at a bad moment: during masking, while a call is being saved, and while the LLM answers.

### `tests/test_no_pii_stored.py`

New: a user with 225 calls is erased, and then their ID is in no table. It reads every table there is, so it will also notice a table that someone adds later and forgets to clean.

### Tests outside pytest

We erased a user in the middle of heavy traffic, 8 times, and searched Postgres's raw files. The results are in `docs/TESTING.md`, under 5.4.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why does our copy of the receipt have no user ID?
2. Why is a hash of the user ID not a good solution either?
3. What was the race condition, and how did we close it?
4. What does `FOR SHARE` do?
5. Why must an app stop sending requests before it erases a user?
6. You delete a row. Why can its content still be on the disk?
7. The law may ask you to erase data, and also to keep it. What would you do?
8. Why is it fine to erase a user who doesn't exist?

## New terms

- **Erasure:** removing everything that is stored about a person.
- **Receipt:** our proof that an erasure happened, and when.
- **Race condition:** a mistake that only happens when two things run at an unlucky moment.
- **Lock:** a sign that says "wait until I'm done". It can be for one row or a whole table.
- **Idempotent:** doing it twice has the same effect as doing it once. The second erasure deletes nothing more.
- **UUID:** a very long random number, used as a name that nobody else has.
- **Hash:** a fingerprint of a text. The same text always gives the same fingerprint.
- **WAL (write-ahead log):** Postgres's journal of all changes.
- **VACUUM:** Postgres's own cleaning, which removes deleted rows.
- **Retention:** how long data must, or may, be kept.
- **Gazette:** the official paper in which India's government publishes laws and rules.
