# DPDP Shield

A proxy that hides Indian personal data before it reaches an LLM (an AI model such as the ones behind chatbots).

> **Status: being built in the open.** Today the proxy checks consent, masks six types of personal data, asks an LLM, puts the real values back in the reply, and records the call without its content. One call erases a user. The final accuracy score, and running the app itself in Docker, are planned, not done. Don't use it with real personal data yet. See the [roadmap](docs/ROADMAP.md).

## The problem

Rahul messages the AI support chat of a loan app. (Rahul and all his details are made up.)

> bhai mera loan atka hai, aadhar 2345 6789 0124, PAN ABCPK1234F, paisa rahul92@okaxis pe bhejna

Most apps send that exact text to an outside LLM company. That causes three problems:

| Problem | What goes wrong |
|---|---|
| **Leak** | The LLM company receives Rahul's Aadhaar, although it isn't needed to help him |
| **No proof** | Rahul asks who allowed this, and the app has no record |
| **No clean delete** | Rahul asks to be deleted, and nobody knows everywhere his data went |

India's Digital Personal Data Protection (DPDP) Act covers how companies handle data like this.

## The solution

DPDP Shield sits between the app and the LLM, so every call gets the same protection:

1. **Check consent.** No consent for this purpose means the LLM is never called.
2. **Mask personal data:** Aadhaar, PAN, phone, UPI ID, bank account and IFSC.
3. **Log the purpose** of every call, without saving the message.
4. **Restore real values** in the reply, so Rahul sees a normal answer.
5. **Erase a user** with one call.

All five work today. The LLM sees only this:

> bhai mera loan atka hai, aadhar [AADHAAR_1], PAN [PAN_1], paisa [UPI_1] pe bhejna

## Run it

You need [uv](https://docs.astral.sh/uv/), a tool that installs Python and libraries, and [Docker](https://docs.docker.com/get-started/get-docker/), which runs the database.

```bash
git clone https://github.com/harshhrathoree/dpdpshield.git
cd dpdpshield
uv sync
cp .env.example .env
uv run python -c "import secrets; print(secrets.token_urlsafe(32)); print(secrets.token_urlsafe(32))"
```

The last command prints two random keys. Open `.env` and fill it in:

- `SHIELD_API_KEY`: the first key. Apps must send it to use the proxy.
- `POSTGRES_PASSWORD`: the second key. It protects the database.
- `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`: from any LLM provider that accepts OpenAI's message format. We tested with Groq. You can leave these three as they are if you only want to look around.

Then start the database and the server:

```bash
docker compose up -d --wait
uv run uvicorn shield.main:app --reload
```

Open http://localhost:8000/ready. You should see `{"status":"ready"}`.

### Send a message

First tell the proxy that the user agrees to a purpose. Without this, the next command gets `403`:

```bash
curl -s -X POST localhost:8000/consents \
  -H "Authorization: Bearer $(grep '^SHIELD_API_KEY=' .env | cut -d= -f2-)" \
  -H "X-User-Id: demo-user" -H "X-Purpose: loan_support"
```

Now send a message. This calls the LLM in your `.env`, so use made-up data:

```bash
curl -s localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer $(grep '^SHIELD_API_KEY=' .env | cut -d= -f2-)" \
  -H "X-User-Id: demo-user" -H "X-Purpose: loan_support" \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Mera account 12345678901 hai. Bank ko 2 line ka complaint likh do ki paise nahi aaye, account number ke saath."}]}'
```

If the reply uses the account number, you see the real one, because the proxy put it back. The LLM saw only `[ACCOUNT_1]`.

See what was recorded. The message is not there:

```bash
docker compose exec postgres psql -U shield -c "SELECT * FROM calls"
```

To withdraw consent, send the first command again with `DELETE` instead of `POST`.

To erase everything about this user:

```bash
curl -s -X DELETE localhost:8000/users \
  -H "Authorization: Bearer $(grep '^SHIELD_API_KEY=' .env | cut -d= -f2-)" \
  -H "X-User-Id: demo-user"
```

You get a receipt with a number, the time, and how many rows were deleted. The app should stop sending requests for this user first, because refused requests are recorded too.

An app that uses OpenAI's library needs three changes: `base_url="http://localhost:8000/v1"`, your `SHIELD_API_KEY` as its `api_key`, and the two headers in `extra_headers`. The user ID must be random, not a phone number or email. Only plain chat messages work so far. Streaming, tools and options such as `temperature` are refused with a clear error.

### See the masking

This shows the labels without calling an LLM (all values are made up):

```bash
uv run python -c "from shield.masking import mask; print(mask(['aadhar 2345 6789 0124, PAN ABCPK1234F'])[0])"
```

It prints `['aadhar [AADHAAR_1], PAN [PAN_1]']`.

### Run the tests

They use their own empty database, never the real one:

```bash
docker compose up -d --wait postgres-test
uv run pytest
```

## Limits

- This project is DPDP-aligned, not certified as compliant, and nothing here is legal advice.
- It won't detect names, addresses, emails or card numbers.
- No detector is perfect. We will publish measured results, including what it misses. The [testing log](docs/TESTING.md) already lists the misses we know about, under 2.9 and 3.4.
- All apps share one key, and nothing limits how many requests they send.
- The proxy believes the app when it says that a user agreed. Asking the user properly is the app's job.
- **Erasing may conflict with a coming rule.** From about May 2027, India's DPDP Rules ask companies to keep personal data and logs for at least one year, even if the user deletes their account. DPDP Shield erases at once. [Decision 68](DECISIONS.md) has the details. Ask a lawyer before using this for real people.
- Erasing covers only what DPDP Shield stores, not the app's own data or what the LLM company keeps. Deleted rows also stay in Postgres's raw files for a while, as the [Phase 5 guide](docs/phases/phase-5.md) explains.
- Records are kept until the user is erased. Nothing deletes old ones by itself.

## Documents

- [Architecture](docs/ARCHITECTURE.md): how the parts fit together
- [Roadmap](docs/ROADMAP.md): what is done and what is next
- [Decisions](DECISIONS.md): what we chose and why
- [Testing log](docs/TESTING.md): what we tested and the real results
- Phase guides, with what we achieved and every file's code explained: [Phase 0](docs/phases/phase-0.md), [Phase 1](docs/phases/phase-1.md), [Phase 2](docs/phases/phase-2.md), [Phase 3](docs/phases/phase-3.md), [Phase 4](docs/phases/phase-4.md), [Phase 5](docs/phases/phase-5.md)
