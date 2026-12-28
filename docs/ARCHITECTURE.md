# Architecture

How DPDP Shield fits together. We update this file at the end of every phase.

## What exists today (after Phase 3)

```
Your app
  | POST /v1/chat/completions  (API key)
  v
1. Check size, API key and form      -> 413 / 401 / 422 if bad
2. Mask PII; keep label -> real value in memory for this request only
3. Send the masked messages to the LLM   -> 502 if it fails
4. Put real values back into the reply and return it
```

If step 1 or 2 fails, nothing is sent to the LLM.

Which file does what:

```
main.py  -->  masking.py: mask()     -->  detectors.py  -->  checksum.py
         -->  llm_client.py          -->  the LLM
         -->  masking.py: restore()
         -->  config.py              <--  .env
```

`main.py` loads the settings first. If they are missing or wrong, the app doesn't start. `GET /health` says that the app is running, and needs no key.

Separate from the app, we measure the detector:

```
eval/messages_*.jsonl  -->  eval/fill_values.py  -->  messages + answer key  -->  eval/score.py
(templates)                                                                            |
                                                                             shield/detectors.py
```

## The finished design

Planned. The headers `X-User-Id` and `X-Purpose`, and steps 2 and 4, come in Phase 4.

```
Your app
  | POST /v1/chat/completions  (API key, X-User-Id, X-Purpose)
  v
1. Check size, API key and form      -> 413 / 401 / 422 if bad
2. Check consent for user + purpose  -> 403 if missing (the refusal is logged)
3. Mask PII; keep label -> real value in memory for this request only
4. Write the call log to Postgres (PII counts only, never message text)
5. Send the masked messages to the LLM   -> 502 if it fails
6. Put real values back into the reply, save the final status, return it
```

PII means details that identify a person, such as an Aadhaar number.

If step 2, 3 or 4 fails, nothing is sent to the LLM. This is called **failing closed**: when unsure, protect the user.

## Parts

| File | Job | Status |
|---|---|---|
| `shield/config.py` | Read and check settings | Built |
| `shield/main.py` | Web addresses, and the order of the steps above | Built, without consent and logging |
| `shield/checksum.py` | Check Aadhaar's last digit | Built |
| `shield/detectors.py` | Find PII in text | Built |
| `shield/masking.py` | Swap PII for labels, and back again | Built |
| `shield/llm_client.py` | Call the LLM | Built |
| `shield/database.py`, `shield/schema.sql` | Connect to Postgres; define the tables | Phase 4 |
| `shield/consent.py` | Give, withdraw and check consent | Phase 4 |
| `shield/erasure.py` | Delete a user | Phase 5 |
| `eval/` | Measure how much PII we catch | Built. The exam runs in Phase 6 |

## Where personal data can be

| Place | Real PII from messages? | User ID? |
|---|---|---|
| Memory, during one request | Yes | Yes |
| Postgres | No, only counts such as "PAN: 1" | Yes, until erased |
| Server logs | No | No |
| LLM provider | No, except anything the detector misses | No |

This table is the design goal. Phase 3 tests check the server logs and what the LLM provider receives. There is no database and no user ID yet, so the rest is checked in Phases 4 and 5.

The LLM provider has its own rules for keeping the masked messages. Decision 56 says what Groq's docs promise.
