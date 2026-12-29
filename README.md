# DPDP Shield

[![Your Aadhaar is none of the AI's business. A rubber stamp covers personal details in a chat message.](demo/files/share.png)](https://dpdpshield-gateway.vercel.app)

**[Try the live demo](https://dpdpshield-gateway.vercel.app)** · [How it works](docs/ARCHITECTURE.md) · [Test results](docs/TESTING.md) · [Decisions](DECISIONS.md) · [Roadmap](docs/ROADMAP.md)

A proxy that hides Indian personal data before it reaches an LLM (an AI model such as the ones behind chatbots).

[![Tests](https://github.com/harshhrathoree/dpdpshield/actions/workflows/tests.yml/badge.svg)](https://github.com/harshhrathoree/dpdpshield/actions/workflows/tests.yml)

> **Status:** all nine phases are done. This is a learning project. **Don't use it with real personal data:** in our final test, 1 in 5 bank account numbers leaked. See [the score](#how-well-does-it-work) and [the limits](#limits).

## The problem

Rahul messages the AI support chat of a loan app. (Rahul and all his details are made up.)

> bhai mera loan atka hai, aadhar 2345 6789 0124, PAN ABCPK1234F, paisa rahul92@okaxis pe bhejna

Most apps send that exact text to an outside LLM company. That causes three problems:

| Problem | What goes wrong |
|---|---|
| **Leak** | The LLM company receives Rahul's Aadhaar, although it isn't needed to help him |
| **No proof** | Rahul asks who allowed this, and the app has no record |
| **No clean delete** | Rahul asks to be deleted, and nobody knows everywhere his data went |

### Why it matters now

India's Digital Personal Data Protection (DPDP) law covers how companies handle data like this. These are official sources:

| Source | What it says |
|---|---|
| [DPDP Rules 2025](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), rule 6(1)(a) | Minimum protections include "encryption, obfuscation, masking or the use of virtual tokens mapped to that personal data" |
| [DPDP Act 2023](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf), sections 6 and 12, and the Schedule | Consent for a specified purpose, a right to erasure, and fines of up to 250 crore rupees for not taking reasonable security safeguards |
| [Government press release, 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2353332&lang=2&reg=48) | The main duties and rights are due to start on 13 May 2027 |
| [Reserve Bank guidance on AI in finance](https://rbi.org.in/Scripts/BS_CircularIndexDisplay.aspx?Id=13782), paragraph 118 | Before giving data to an outside AI service, understand how it will be "collected, processed, stored, retained" |

This is a learning project. Nobody has certified it, and this is not legal advice.

## The solution

DPDP Shield sits between the app and the LLM, so every call gets the same protection:

1. **Check consent.** No consent for this purpose means the LLM is never called.
2. **Mask personal data:** Aadhaar, PAN, phone, UPI ID, bank account and IFSC.
3. **Log the purpose** of every call, without saving the message.
4. **Restore real values** in the reply, so Rahul sees a normal answer.
5. **Erase a user** with one call.

All five work today. The LLM sees only this:

> bhai mera loan atka hai, aadhar [AADHAAR_1], PAN [PAN_1], paisa [UPI_1] pe bhejna

## How well does it work?

We wrote 360 test messages before we built the detector, never tuned it on them, and scored it once. All values in them are made up.

| Type | Values | Found, with the right label | Leaked |
|---|---|---|---|
| Aadhaar | 61 | 98.4% | 0 |
| PAN | 63 | 98.4% | 0 |
| Phone | 65 | 100% | 0 |
| UPI ID | 61 | 100% | 0 |
| IFSC | 62 | 100% | 0 |
| **Bank account** | 63 | **77.8%** | **13** |

- **Our target** was 97% on Aadhaar, PAN and UPI, separately for Hinglish and Hindi, and for English. We reached it.
- **Bank accounts are weak.** We find them only near a word such as "account" or "khata". `salary isi 272673414025239 me bhejna` leaks.
- **Real messages may score lower.** The exam is small, and the AI that helped to write the detector also wrote 290 of the 360 messages. In the 70 messages written by a person, only 3 of 11 accounts were found.
- 3 of the 66 messages without personal data were changed for no reason. For example, a ticket number was hidden as a phone number.

The [testing log](docs/TESTING.md) has every table and every miss, under 6.1 and 6.2.

## Try it online

https://dpdpshield-gateway.vercel.app shows what the AI would get, before anything is sent. After you agree, it asks a real AI, shows what was stored about you, and lets you erase it.

- **Use made-up data only.** The demo has the same weaknesses as the table above.
- It runs on free plans: 90 messages a day for everyone together, and 5 for each visitor. The preview has no limit.
- The hidden text goes to Groq in the USA. The record, without your text, is in a Neon database in Singapore and is deleted after a day, the next time someone uses the demo.

The [Phase 7 guide](docs/phases/phase-7.md) explains how it works.

## Run it

You need [Docker](https://docs.docker.com/get-started/get-docker/).

```bash
git clone https://github.com/harshhrathoree/dpdpshield.git
cd dpdpshield
cp .env.example .env
openssl rand -hex 32
openssl rand -hex 32
```

The last two commands print two random keys. Open `.env` and fill it in before the first start:

- `SHIELD_API_KEY`: the first key. Apps must send it to use the proxy.
- `POSTGRES_PASSWORD`: the second key. It protects the database.
- `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`: from any LLM provider that accepts OpenAI's message format. We tested with Groq. You can leave these three as they are if you only want to look around.

Then start everything:

```bash
docker compose up -d --build --wait
```

Open http://localhost:8000/ready. You should see `{"status":"ready"}`. If the app doesn't start, `docker compose logs app` says why.

To stop it, run `docker compose down`. Your data stays.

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
docker compose exec app .venv/bin/python -c "from shield.masking import mask; print(mask(['aadhar 2345 6789 0124, PAN ABCPK1234F'])[0])"
```

It prints `['aadhar [AADHAAR_1], PAN [PAN_1]']`.

## Change the code

You also need [uv](https://docs.astral.sh/uv/), a tool that installs Python and libraries. This runs the app outside Docker and restarts it after every change:

```bash
uv sync
docker compose stop app
docker compose up -d --wait postgres
uv run uvicorn shield.main:app --reload
```

The tests use their own empty database, never the real one. GitHub also runs them after every push.

```bash
docker compose up -d --wait postgres-test
uv run pytest
```

## Limits

- This project is DPDP-aligned, not certified as compliant, and nothing here is legal advice.
- **It misses personal data.** About 1 in 5 bank account numbers of our exam leaked. The [testing log](docs/TESTING.md) lists more known misses, under 2.9, 3.4 and 6.2.
- It doesn't look for names, addresses, emails or card numbers at all.
- All apps share one key, and nothing limits how many requests they send.
- The proxy believes the app when it says that a user agreed. Asking the user properly is the app's job.
- **Erasing may conflict with a coming rule.** From about May 2027, India's DPDP Rules ask companies to keep personal data and logs for at least one year, even if the user deletes their account. DPDP Shield erases at once. [Decision 68](DECISIONS.md) has the details. Ask a lawyer before using this for real people.
- Erasing covers only what DPDP Shield stores, not the app's own data or what the LLM company keeps. Deleted rows also stay in Postgres's raw files for a while, as the [Phase 5 guide](docs/phases/phase-5.md) explains.
- Records are kept until the user is erased. Nothing deletes old ones by itself, except in the online demo.

## Documents

- [Architecture](docs/ARCHITECTURE.md): how the parts fit together
- [Roadmap](docs/ROADMAP.md): what is done and what is next
- [Decisions](DECISIONS.md): what we chose and why
- [Testing log](docs/TESTING.md): what we tested and the real results
- Phase guides, with what we achieved and every file's code explained: [Phase 0](docs/phases/phase-0.md), [Phase 1](docs/phases/phase-1.md), [Phase 2](docs/phases/phase-2.md), [Phase 3](docs/phases/phase-3.md), [Phase 4](docs/phases/phase-4.md), [Phase 5](docs/phases/phase-5.md), [Phase 6](docs/phases/phase-6.md), [Phase 7](docs/phases/phase-7.md), [Phase 8](docs/phases/phase-8.md), [Phase 9](docs/phases/phase-9.md)

## Licence

The code is under the [MIT licence](LICENSE): anyone may use, change and share it, if they keep the copyright notice. It comes without any warranty. The font Anek in `demo/files/` has its own [open licence](demo/files/anek-license.txt).
