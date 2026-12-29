# Architecture

How DPDP Shield fits together. We update this file at the end of every phase.

## What exists today (after Phase 9)

```
Your app
  | POST /v1/chat/completions  (API key, X-User-Id, X-Purpose)
  v
1. Check size, API key, form and headers   -> 413 / 401 / 422 if bad
2. Check consent for user + purpose        -> 403 if missing (the refusal is logged)
3. Mask PII; keep label -> real value in memory for this request only
4. Check consent again, and in the same step write the call log to Postgres
   (PII counts only, never message text)   -> 403 if the user was erased meanwhile
5. Send the masked messages to the LLM     -> 502 if it fails
6. Save the final status, put real values back into the reply, return it
```

PII means details that identify a person, such as an Aadhaar number.

If step 1, 2, 3 or 4 fails, nothing is sent to the LLM. This is called **failing closed**: when unsure, protect the user. If Postgres is away, the answer is 503.

Other addresses:

| Address | Job | Key needed? |
|---|---|---|
| `POST /consents`, `DELETE /consents` | A user agrees to a purpose, or no longer agrees | Yes |
| `DELETE /users` | Delete everything about a user, and return a receipt | Yes |
| `GET /health` | The app is running | No |
| `GET /ready` | The app can also reach the database | No |

Which file does what:

```
main.py  -->  consent.py, call_log.py,
              erasure.py               -->  database.py  -->  Postgres (compose.yaml)
         -->  masking.py               -->  detectors.py  -->  checksum.py
         -->  llm_client.py            -->  the LLM
         -->  config.py                <--  .env
```

`main.py` loads the settings first. If they are missing or wrong, or Postgres can't be reached, the app doesn't start.

Separate from the app, we measure the detector:

```
eval/messages_*.jsonl  -->  eval/fill_values.py  -->  messages + answer key  -->  eval/score.py
(templates)                                                                            |
                                                                             shield/detectors.py
```

## How it runs

```
compose.yaml  -->  app (built from the Dockerfile)  -->  postgres  -->  a volume, which keeps the data
                   localhost:8000                        localhost:5435
```

Both can be reached only from this computer. The settings come from `.env` when the app starts, and are not in the image. GitHub runs the tests after every push (`.github/workflows/tests.yml`).

## The online demo

A second, small app in `demo/`, at https://dpdpshield-gateway.vercel.app. It calls the functions of `shield/main.py` directly, so the steps above are the same. The proxy's own addresses don't exist there.

```
Browser  -->  Vercel, Singapore: demo/main.py  -->  shield/  -->  Neon, Singapore (Postgres)
(page.html, and demo/files/)                                -->  Groq, USA (the LLM)
```

| Address | Job |
|---|---|
| `GET /` | The page |
| `GET /files/...` | Its style, script, fonts and pictures. Only names on a fixed list |
| `POST /demo/preview` | Show the masked text. Saves nothing, sends nothing on |
| `POST /demo/send` | Needs the visitor's consent. Masks, asks the LLM, returns the reply |
| `GET /demo/stored` | Every row about this visitor |
| `DELETE /demo/me` | Erase this visitor, and return a receipt |

- A random ID in a cookie says who the visitor is. Scripts can't read it.
- `demo/limits.py` allows 5 messages a day for each visitor and 90 for everyone, and deletes the demo's rows after one day.
- The keys are in Vercel's settings. A new version goes online with `npx vercel deploy --prod`.

## Parts

| File | Job | Status |
|---|---|---|
| `shield/config.py` | Read and check settings | Built |
| `shield/main.py` | Web addresses, and the order of the steps above | Built |
| `shield/checksum.py` | Check Aadhaar's last digit | Built |
| `shield/detectors.py` | Find PII in text | Built |
| `shield/masking.py` | Swap PII for labels, and back again | Built |
| `shield/llm_client.py` | Call the LLM | Built |
| `shield/database.py`, `shield/schema.sql` | Connect to Postgres; define the tables | Built |
| `shield/consent.py` | Give, withdraw and check consent | Built |
| `shield/call_log.py` | Record every call, without its content | Built |
| `Dockerfile`, `.dockerignore` | Pack the app into an image, without any key | Built |
| `compose.yaml` | Start the app and Postgres in Docker | Built |
| `.github/workflows/tests.yml` | Run the tests on GitHub | Built |
| `shield/erasure.py` | Delete a user, and write a receipt | Built |
| `demo/main.py`, `demo/limits.py` | The online demo: addresses, limits, cleanup | Built |
| `demo/page.html`, `demo/files/` | The page, and its style, script, fonts and pictures | Built |
| `vercel.json`, `.vercelignore` | How Vercel runs the demo, and which files it gets | Built |
| `eval/` | Measure how much PII we catch | Built. The exam was used on 2026-12-28 |

## Where personal data can be

| Place | Real PII from messages? | User ID? |
|---|---|---|
| Memory, during one request | Yes | Yes |
| Postgres | No, only counts such as "PAN: 1" | Yes, until erased |
| Server logs | No | No |
| LLM provider | No, except anything the detector misses | No |

Automated tests check what reaches Postgres, the server logs and the LLM provider. They also check that an erased user is in no table. Deleted rows stay in Postgres's raw files until it overwrites them. The [Phase 5 guide](phases/phase-5.md) says how to clean them.

The user ID must not be personal data itself, so an ID that is mostly a phone number, PAN or Aadhaar is refused.

The LLM provider has its own rules for keeping the masked messages. Decision 56 says what Groq's docs promise.
