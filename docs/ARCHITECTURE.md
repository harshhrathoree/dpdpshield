# Architecture

How DPDP Shield fits together. We update this file at the end of every phase.

## What exists today (after Phase 2)

```
Browser or app  -->  Uvicorn (web server)  -->  shield/main.py  -->  GET /health
                                                      |
                                                shield/config.py  <--  .env
```

`main.py` loads the settings first. If they are missing or wrong, the app doesn't start.

Masking and restoring work too, but the app doesn't use them yet. Phase 3 connects them.

```
messages     -->  masking.py: mask()     -->  masked messages + (label -> real value)
                      |
                  detectors.py  -->  checksum.py

LLM's reply  -->  masking.py: restore()  -->  reply with real values
```

Separate from the app, we measure the detector:

```
eval/messages_*.jsonl  -->  eval/fill_values.py  -->  messages + answer key  -->  eval/score.py
(templates)                                                                            |
                                                                             shield/detectors.py
```

## The finished design

```
Your app
  | POST /v1/chat/completions  (API key, X-User-Id, X-Purpose)
  v
1. Check API key and request shape   -> 401 / 422 if bad
2. Check consent for user + purpose  -> 403 if missing (the refusal is logged)
3. Mask PII; keep label -> real value in memory for this request only
4. Write the call log to Postgres (PII counts only, never message text)
5. Send the masked messages to the LLM
6. Put real values back into the reply, save the final status, return it
```

PII means details that identify a person, such as an Aadhaar number.

If step 2, 3 or 4 fails, nothing is sent to the LLM. This is called **failing closed**: when unsure, protect the user.

## Parts

| File | Job | Status |
|---|---|---|
| `shield/config.py` | Read and check settings | Built |
| `shield/main.py` | Web addresses, and the order of the steps above | Health check only |
| `shield/checksum.py` | Check Aadhaar's last digit | Built |
| `shield/detectors.py` | Find PII in text | Built, not connected to the app yet |
| `shield/masking.py` | Swap PII for labels, and back again | Built, not connected to the app yet |
| `shield/llm_client.py` | Call the LLM | Phase 3 |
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

This table is the design goal. Tests in Phases 3 to 5 will check it.
