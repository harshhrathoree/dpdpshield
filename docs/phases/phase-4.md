# Phase 4: Postgres, consent and the purpose log

Finished on 2026-12-28. The code below is shown as it was at the end of this phase, with its comments left out. Later phases may change it.

## What we achieved

**Goal:** the LLM is only called when the user has agreed to that purpose, and every call is on record, without its content.

- An app can record that a user agrees to a purpose, or no longer agrees.
- Without consent for that purpose, the LLM is never called.
- Every request with the right form leaves one row: who, why, when, how it ended, and how many values of each type we masked.
- No message and no PII is stored. We searched the tables, Postgres's raw files and the logs.
- If the database is away, nothing is sent to the LLM.
- 513 automated tests, all passing.

**Not built yet:**

- Erasing a user. That is Phase 5. Old rows are also never deleted yet.
- **We believe the app.** If it says that a user agreed, we save that. We don't know what the user was shown, or whether they were asked at all.
- All apps share one key, so any app can give or withdraw consent for any user.
- An app can't ask us for a list of a user's consents or calls. So far you need SQL for that.

| Subtask | Result |
|---|---|
| 4.1 | Postgres in Docker, and a separate one for tests |
| 4.2 | Two tables, a connection pool, `GET /ready` |
| 4.3 | `POST /consents` and `DELETE /consents` |
| 4.4 | No consent, no LLM call |
| 4.5 | Every call is recorded before it is made |
| 4.6 | Proof that no PII is stored |

## How the files work together

```
app  -->  main.py  -->  consent.py    -->  Postgres: consents
             |
             |     -->  masking.py                                  (Phase 2)
             |
             |     -->  call_log.py   -->  Postgres: calls
             |
             |     -->  llm_client.py -->  LLM                      (Phase 3)
             |
          database.py  (the connections, and schema.sql with the tables)
```

One chat request goes through these steps. If one fails, the later ones don't run:

| Step | If it fails |
|---|---|
| 1. Check size, key, form and the two headers | 413, 401 or 422 |
| 2. Does this user agree to this purpose? | 403, and a row `no_consent` |
| 3. Mask all messages | 500 |
| 4. Save a row with the status `started` | 503 |
| 5. Ask the LLM | 502, and the row becomes `llm_failed` |
| 6. The row becomes `answered`. Put the real values back | The user still gets the reply if only the row can't be changed |

If Postgres is away in step 2 or 4, the answer is 503.

---

## `compose.yaml` (4.1)

**What it does:** tells Docker which databases to start, so nobody has to install Postgres.

```yaml
services:
  postgres:
    image: postgres:18.7-alpine
    environment:
      POSTGRES_USER: shield
      POSTGRES_DB: shield
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Add POSTGRES_PASSWORD to .env}
    ports:
      - 127.0.0.1:5435:5432
    volumes:
      - postgres-data:/var/lib/postgresql
    healthcheck:
      test: pg_isready --host 127.0.0.1 --username shield --dbname shield
      interval: 2s
      timeout: 3s
      retries: 30
```

- `image` names the ready-made package, with an exact version, so everyone runs the same.
- `${POSTGRES_PASSWORD:?...}` takes the password from `.env`. If it is missing, Docker stops and shows the text.
- `127.0.0.1:5435:5432` means: only this computer can connect, on port 5435. Inside its box, Postgres always uses 5432.
- `volumes` keeps the data outside the container. Without it, removing the container would delete everything.
- `healthcheck` asks Postgres every 2 seconds whether it is ready. `docker compose up --wait` waits for that.

There is a second database, `postgres-test`. It lives in memory (`tmpfs`), so it forgets everything when it stops. **Why:** tests empty the tables all the time, and must never do that to real data.

---

## `shield/schema.sql` (4.2)

**What it does:** defines the two tables.

```sql
SELECT pg_advisory_xact_lock(4202);

CREATE TABLE IF NOT EXISTS consents (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      text NOT NULL,
    purpose      text NOT NULL,
    given_at     timestamptz NOT NULL DEFAULT now(),
    withdrawn_at timestamptz
);

CREATE UNIQUE INDEX IF NOT EXISTS one_active_consent
    ON consents (user_id, purpose) WHERE withdrawn_at IS NULL;

CREATE TABLE IF NOT EXISTS calls (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    text NOT NULL,
    purpose    text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    status     text NOT NULL CHECK (status IN ('no_consent', 'started', 'answered', 'llm_failed')),
    pii_counts jsonb NOT NULL DEFAULT '{}'
);
```

- `CREATE TABLE IF NOT EXISTS` can be repeated safely. The app runs this file at every start.
- `GENERATED ALWAYS AS IDENTITY` numbers the rows by itself.
- `timestamptz` is a moment in time that is clear in every time zone.
- `UNIQUE INDEX ... WHERE withdrawn_at IS NULL` allows only one active consent for each user and purpose. Old, withdrawn ones may stay beside it.
- `CHECK` refuses any status that isn't on the list.
- `jsonb` stores small structures such as `{"PAN": 1, "PHONE": 2}`.
- `pg_advisory_xact_lock` lets only one copy of the app create tables at a time.
- **The most important part is what isn't there:** no column for the message.

---

## `shield/database.py` (4.2)

**What it does:** connects to Postgres.

```python
def make_pool(settings):
    return ConnectionPool(
        kwargs={
            "host": settings.postgres_host,
            "port": settings.postgres_port,
            "user": "shield",
            "dbname": "shield",
            "password": settings.postgres_password.get_secret_value(),
            "connect_timeout": 5,
            "options": "-c statement_timeout=5000",
        },
        min_size=1,
        max_size=10,
        timeout=5,
        check=ConnectionPool.check_connection,
        open=False,
    )


def create_tables(pool):
    with pool.connection() as connection:
        connection.execute(SCHEMA.read_text())
```

- Opening a connection takes time. A pool keeps a few open and lends them to requests.
- `connect_timeout`, `statement_timeout` and `timeout` make sure that a slow database gives an error after about 5 seconds, instead of keeping users waiting.
- `check` tests a connection before we use it. After Postgres restarts, the old ones are dead.
- `with pool.connection()` borrows a connection and gives it back. If everything went well, it saves the changes. If there was an error, it undoes them. Such a group of changes is called a transaction.

---

## `shield/consent.py` (4.3)

**What it does:** remembers which user agreed to which purpose.

```python
def give_consent(connection, user_id, purpose):
    connection.execute(
        """
        INSERT INTO consents (user_id, purpose) VALUES (%s, %s)
        ON CONFLICT (user_id, purpose) WHERE withdrawn_at IS NULL DO NOTHING
        """,
        [user_id, purpose],
    )


def withdraw_consent(connection, user_id, purpose):
    connection.execute(
        """
        UPDATE consents SET withdrawn_at = now()
        WHERE user_id = %s AND purpose = %s AND withdrawn_at IS NULL
        """,
        [user_id, purpose],
    )


def has_consent(connection, user_id, purpose):
    row = connection.execute(
        """
        SELECT 1 FROM consents
        WHERE user_id = %s AND purpose = %s AND withdrawn_at IS NULL
        """,
        [user_id, purpose],
    ).fetchone()
    return row is not None
```

- `%s` marks a place for a value. psycopg sends the values separately from the SQL, so a value can never act as SQL. That prevents an attack called **SQL injection**.
- `ON CONFLICT ... DO NOTHING` means that agreeing twice changes nothing.
- Withdrawing doesn't delete the row. It fills in `withdrawn_at`. So we can still show what was agreed, and when.

---

## `shield/call_log.py` (4.5)

**What it does:** records every chat request, but never what was said.

```python
def log_call(connection, user_id, purpose, status, values=()):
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
    connection.execute("UPDATE calls SET status = %s WHERE id = %s", [status, call_id])
```

- `values` is the dictionary from `mask()`, such as `{"[PAN_1]": "ABCPK1234F"}`. Going through a dictionary gives only its labels, so the real values are never touched.
- `label.strip("[]").split("_")[0]` turns `[PAN_1]` into `PAN`, and `Counter` counts them.
- `RETURNING id` gives back the number of the new row, so we can change its status later.

---

## `shield/main.py`: what is new

### Starting and stopping (4.2)

```python
@asynccontextmanager
async def lifespan(app):
    pool.open()
    try:
        create_tables(pool)
        yield
    finally:
        pool.close()
```

- The part before `yield` runs once when the app starts, the part after it when the app stops.
- If Postgres can't be reached, the app doesn't start. Without the database it could only refuse everything.

```python
@app.exception_handler(psycopg.OperationalError)
def database_failed(request, error):
    log.error("The database failed: %s", type(error).__name__)
    return JSONResponse({"detail": "The database is not available"}, 503)


@app.get("/ready")
def ready():
    with pool.connection() as connection:
        connection.execute("SELECT 1")
    return {"status": "ready"}
```

- `OperationalError` covers a database that is away or too slow. The app gets 503, and only the kind of error is logged.
- `/health` says "the app is running". `/ready` says "it can also do its work", which needs the database.

### Who and why (4.3)

```python
def refuse_pii(user_id):
    for match in find_pii(user_id) if len(user_id) < 32 else []:
        length = match["end"] - match["start"]
        if match["type"] in ("PHONE", "PAN", "AADHAAR") and length > len(user_id) / 2:
            raise ValueError("The user ID looks like personal data. Use a random ID instead")
    return user_id


UserId = Annotated[
    str, Header(alias="X-User-Id", pattern="^[A-Za-z0-9_-]{1,64}$"), AfterValidator(refuse_pii)
]

Purpose = Annotated[str, Header(alias="X-Purpose", pattern="^[a-z_]{1,50}$")]
```

- `Header` reads a value from the headers of a request. **Why not from the address:** web servers log addresses.
- `pattern` allows only certain characters. `^` and `$` mean "from start to end".
- `AfterValidator` runs our own check after that. **Why:** some apps use the phone number as the user ID, and then we would store PII.

```python
@app.post("/consents", dependencies=[Depends(check_api_key)])
def give(user_id: UserId, purpose: Purpose):
    with pool.connection() as connection:
        give_consent(connection, user_id, purpose)
    return {"purpose": purpose, "consent": True}


@app.delete("/consents", dependencies=[Depends(check_api_key)])
def withdraw(user_id: UserId, purpose: Purpose):
    with pool.connection() as connection:
        withdraw_consent(connection, user_id, purpose)
    return {"purpose": purpose, "consent": False}
```

### The chat request (4.4 and 4.5)

```python
def note_end(call_id, status):
    try:
        with pool.connection() as connection:
            finish_call(connection, call_id, status)
    except psycopg.OperationalError as error:
        log.error("Could not note the end of a call: %s", type(error).__name__)


@app.post("/v1/chat/completions", dependencies=[Depends(check_api_key)])
def chat_completions(request: ChatRequest, user_id: UserId, purpose: Purpose):
    with pool.connection() as connection:
        allowed = has_consent(connection, user_id, purpose)
        if not allowed:
            log_call(connection, user_id, purpose, "no_consent")
    if not allowed:
        raise HTTPException(403, "This user has not agreed to this purpose")

    masked_texts, values = mask([message.content for message in request.messages])
    masked_messages = [
        {"role": message.role, "content": text}
        for message, text in zip(request.messages, masked_texts, strict=True)
    ]

    with pool.connection() as connection:
        call_id = log_call(connection, user_id, purpose, "started", values)

    try:
        text, finish_reason = ask_llm(llm, settings.llm_model, masked_messages)
    except LLMError:
        note_end(call_id, "llm_failed")
        raise
    note_end(call_id, "answered")

    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": settings.llm_model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": restore(text, values)},
                "finish_reason": finish_reason,
            }
        ],
    }
```

- The refusal is saved inside the first `with`, but the error is raised after it. An error inside would undo the row.
- The row `started` is saved before the LLM is called. If saving fails, the request stops there. So there is never a call without a record.
- We don't hold a connection while the LLM is writing. That can take a minute, and there are only 10 connections.
- `note_end` doesn't stop the request if it fails. The LLM has already answered, and the call is already on record.

---

## The tests

### `tests/conftest.py`

- `running_app` starts the app once for all tests. If the test database is off, it says which command starts it.
- `database` gives a test a connection and empty tables.

### `tests/test_database.py`

Creating the tables 8 times from 4 threads, stopping a slow query, and replacing a dead connection.

### `tests/test_consent.py`

Consent counts only for the same user and purpose, the history is kept, and 40 equal requests at once save one row. Two lists show which user IDs are refused and which are fine.

### `tests/test_main.py`

New: every reason not to call the LLM, and what the call log says afterwards. One test lets the pretend LLM look into the database, to see that the row is there before the call.

### `tests/test_no_pii_stored.py`

Sends all 75 practice messages three times, then reads every row of every table. Another test lists all columns, so nobody adds one without thinking about PII.

### Tests outside pytest

We switched Postgres off and on under the running server, killed the server during a call, and searched 66 MB of Postgres's raw files. The results are in `docs/TESTING.md`.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why do we save the call before asking the LLM, and not after?
2. A row still says `started` an hour later. What happened?
3. Why don't we delete the row when a user withdraws consent?
4. What is the difference between `/health` and `/ready`?
5. Why is the user ID not part of the web address?
6. How does `%s` protect us from SQL injection?
7. An app uses phone numbers as user IDs. What happens, and why?
8. The app says "this user agreed". Can we prove that the user really did?

## New terms

- **Database:** a program that stores data in tables and finds it again quickly. Ours is Postgres.
- **SQL:** the language for asking a database.
- **Docker image and container:** an image is a packed program, and a container is one running copy of it.
- **Docker Compose:** starts the containers that a file describes.
- **Volume:** storage outside a container, which stays when the container is removed.
- **Port:** a numbered door of a computer. Each server program listens at its own.
- **Schema:** the description of the tables.
- **Index:** a sorted list that lets the database find rows without reading all of them.
- **Transaction:** a group of changes that happen completely or not at all.
- **Connection pool:** a few open connections that all requests share.
- **SQL injection:** an attack in which a value is written so that the database runs it as SQL.
- **Consent:** the user's permission to use their data for one purpose.
- **Purpose:** what the data is used for, such as `loan_support`.
- **Audit log:** a record of who did what, and when. Our table `calls` is one.
- **403:** "I know who you are, but this isn't allowed".
- **503:** "I can't do my work right now, try again later".
