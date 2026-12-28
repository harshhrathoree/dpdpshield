# DPDP Shield

A proxy that hides Indian personal data before it reaches an LLM (an AI model such as the ones behind chatbots).

> **Status: being built in the open.** Today the code can find and mask the six types of personal data and put them back, but the server doesn't use it yet: it only answers a health check. Calling an LLM, consent and erasure are planned, not finished. See the [roadmap](docs/ROADMAP.md).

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

DPDP Shield sits between the app and the LLM, so every call gets the same protection. When finished, it will:

1. **Check consent.** No consent for this purpose means the LLM is never called.
2. **Mask personal data:** Aadhaar, PAN, phone, UPI ID, bank account and IFSC.
3. **Log the purpose** of every call, without saving the message.
4. **Restore real values** in the reply, so Rahul sees a normal answer.
5. **Erase a user** with one call.

The LLM would see only this:

> bhai mera loan atka hai, aadhar [AADHAAR_1], PAN [PAN_1], paisa [UPI_1] pe bhejna

## Run it

You need [uv](https://docs.astral.sh/uv/), a tool that installs Python and libraries.

```bash
git clone https://github.com/harshhrathoree/dpdpshield.git
cd dpdpshield
uv sync
cp .env.example .env
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Open `.env` and put the key printed by the last command after `SHIELD_API_KEY=`. You can leave the three `LLM_` lines as they are for now, because the server doesn't call an LLM yet. Then start the server:

```bash
uv run uvicorn shield.main:app --reload
```

Open http://localhost:8000/health. You should see `{"status":"ok"}`.

Run the tests with `uv run pytest`.

To see the masking work, run this (all values are made up):

```bash
uv run python -c "from shield.masking import mask; print(mask(['aadhar 2345 6789 0124, PAN ABCPK1234F'])[0])"
```

It prints `['aadhar [AADHAAR_1], PAN [PAN_1]']`.

## Limits

- This project is DPDP-aligned, not certified as compliant, and nothing here is legal advice.
- It won't detect names, addresses, emails or card numbers.
- No detector is perfect. We will publish measured results, including what it misses. The [testing log](docs/TESTING.md) already lists the misses we know about, under 2.9.

## Documents

- [Architecture](docs/ARCHITECTURE.md): how the parts fit together
- [Roadmap](docs/ROADMAP.md): what is done and what is next
- [Decisions](DECISIONS.md): what we chose and why
- [Testing log](docs/TESTING.md): what we tested and the real results
- Phase guides, with what we achieved and every file's code explained: [Phase 0](docs/phases/phase-0.md), [Phase 1](docs/phases/phase-1.md), [Phase 2](docs/phases/phase-2.md)
