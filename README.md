# DPDP Shield

A proxy that hides Indian personal data before it reaches an LLM (an AI model such as the ones behind chatbots).

> **Status: being built in the open.** Today the proxy works: it masks the six types of personal data, asks an LLM, and puts the real values back in the reply. Consent checks, the purpose log and erasure are planned, not built. Don't use it with real personal data yet. See the [roadmap](docs/ROADMAP.md).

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

Steps 2 and 4 work today. The LLM sees only this:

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

Open `.env` and fill it in:

- `SHIELD_API_KEY`: the key printed by the last command. Apps must send it to use the proxy.
- `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`: from any LLM provider that accepts OpenAI's message format. We tested with Groq. You can leave these three as they are if you only want to look around.

Then start the server:

```bash
uv run uvicorn shield.main:app --reload
```

Open http://localhost:8000/health. You should see `{"status":"ok"}`.

### Send a message

This calls the LLM in your `.env`. Use made-up data:

```bash
curl -s localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer $(grep '^SHIELD_API_KEY=' .env | cut -d= -f2-)" \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Mera account 12345678901 hai. Bank ko 2 line ka complaint likh do ki paise nahi aaye, account number ke saath."}]}'
```

If the reply uses the account number, you see the real one, because the proxy put it back. The LLM saw only `[ACCOUNT_1]`.

An app that uses OpenAI's library needs two changes: `base_url="http://localhost:8000/v1"`, and your `SHIELD_API_KEY` as its `api_key`. Only plain chat messages work so far. Streaming, tools and options such as `temperature` are refused with a clear error.

### See the masking

This shows the labels without calling an LLM (all values are made up):

```bash
uv run python -c "from shield.masking import mask; print(mask(['aadhar 2345 6789 0124, PAN ABCPK1234F'])[0])"
```

It prints `['aadhar [AADHAAR_1], PAN [PAN_1]']`.

Run the tests with `uv run pytest`.

## Limits

- This project is DPDP-aligned, not certified as compliant, and nothing here is legal advice.
- It won't detect names, addresses, emails or card numbers.
- No detector is perfect. We will publish measured results, including what it misses. The [testing log](docs/TESTING.md) already lists the misses we know about, under 2.9 and 3.4.
- All apps share one key, and nothing limits how many requests they send.

## Documents

- [Architecture](docs/ARCHITECTURE.md): how the parts fit together
- [Roadmap](docs/ROADMAP.md): what is done and what is next
- [Decisions](DECISIONS.md): what we chose and why
- [Testing log](docs/TESTING.md): what we tested and the real results
- Phase guides, with what we achieved and every file's code explained: [Phase 0](docs/phases/phase-0.md), [Phase 1](docs/phases/phase-1.md), [Phase 2](docs/phases/phase-2.md), [Phase 3](docs/phases/phase-3.md)
