-- The tables. The app runs this file at every start, so every line must be safe to repeat.

-- If two copies of the app start together, the second waits here until the first is done.
-- The number means nothing. It only has to be the same for both.
SELECT pg_advisory_xact_lock(4202);

-- One row each time a user agrees to a purpose, such as "loan_support".
-- Withdrawing fills in withdrawn_at. We keep the row, to show what was agreed and when.
CREATE TABLE IF NOT EXISTS consents (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      text NOT NULL,
    purpose      text NOT NULL,
    given_at     timestamptz NOT NULL DEFAULT now(),
    withdrawn_at timestamptz
);

-- A user can have only one active consent for each purpose. This also makes the search fast.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_consent
    ON consents (user_id, purpose) WHERE withdrawn_at IS NULL;

-- One row for each chat request. There is no column for the message, on purpose.
CREATE TABLE IF NOT EXISTS calls (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    text NOT NULL,
    purpose    text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    -- no_consent: refused, the LLM was not called.
    -- started:    we were about to call the LLM. If it stays like this, the app stopped
    --             before it could note the end.
    -- answered, llm_failed: how the call ended.
    status     text NOT NULL CHECK (status IN ('no_consent', 'started', 'answered', 'llm_failed')),
    -- How many different values we masked, such as {"PAN": 1}. Never the values.
    pii_counts jsonb NOT NULL DEFAULT '{}'
);

-- Finds all calls of one user quickly, however long the table is. Erasing needs this.
CREATE INDEX IF NOT EXISTS calls_of_user ON calls (user_id);

-- One row for each erasure. There is no user ID, on purpose: a list of erased users
-- would mean that they are not gone.
CREATE TABLE IF NOT EXISTS receipts (
    id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    erased_at timestamptz NOT NULL DEFAULT now(),
    consents  integer NOT NULL,
    calls     integer NOT NULL
);
