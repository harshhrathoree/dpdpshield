# Testing log

What we tested, how to repeat it, and what really happened.

## 0.1 Git ignore rules (2026-12-28): PASSED

**Why:** a secret pushed to a public repo must be treated as leaked.

```bash
git check-ignore -v .env .memsearch/x .venv/x shield/__pycache__/x .pytest_cache/x .DS_Store
git check-ignore -v .env.example README.md
```

- **Expected:** the first command prints one rule per path. The second prints nothing, because those files should be published.
- **Result:** the first printed all 6 rules. The second printed nothing (exit code 1, meaning "not ignored").

## 0.1 Docker engine (2026-12-28): PASSED on the second try

**Why:** Postgres will run inside Docker.

```bash
docker version
docker run --rm hello-world
```

- **Expected:** `docker version` shows a "Server" section, and the second command prints "Hello from Docker!".
- **First try, failed:** Docker Desktop 4.77.0 was open, but gave no answer within 10 seconds.
- **Fix:** removed the app, kept its data folder, and installed Docker Desktop 4.103.0.
- **Second try, passed:** engine 29.10.2 answered, and `hello-world` printed "Hello from Docker!".
- **If it freezes again:** check free disk space first. The disk was 98% full at the time. That may have been the cause, but we did not prove it.

## 0.2 Python project (2026-12-28): PASSED

**Why:** anyone who downloads the project should get exactly the same library versions.

```bash
uv lock --check       # does uv.lock match pyproject.toml?
rm -rf .venv          # delete the installed libraries (safe: the next line rebuilds them)
uv sync --locked      # reinstall the exact versions from uv.lock
uv run pytest
```

- **Expected:** the first three commands succeed. pytest starts but finds no tests yet.
- **Result:** 24 packages reinstalled from the lock file. Python 3.12.9, FastAPI 0.169.1, Uvicorn 0.58.0 and pytest 9.2.0 all import. FastAPI's test client imports with no warnings. pytest exited with code 5, which means "no tests found".

## 0.3 Settings and health check (2026-12-28): PASSED

**Automated tests**

```bash
uv run pytest -v
```

| Test | What it proves |
|---|---|
| `test_good_key_is_accepted` | A 32-character key loads |
| `test_missing_key_is_refused` | No key means no app |
| `test_short_key_is_refused_without_printing_it` | A bad key is refused, and the error doesn't show it |
| `test_printing_settings_hides_the_key` | Printing the settings shows stars, not the key |
| `test_health_says_ok` | `GET /health` replies `{"status": "ok"}` |

- **Result:** 5 passed.
- **Does the test really catch the problem?** We set `hide_input_in_errors=False` in a temporary copy. `test_short_key_is_refused_without_printing_it` failed, as it should.

**Real server**

```bash
uv run uvicorn shield.main:app --reload
curl localhost:8000/health      # in a second terminal
```

- **Expected:** `{"status":"ok"}`
- **Result:** the same, with status 200. We used port 8123 for our run. An unknown address gave 404.

**Refusing to start**

- **No key:** stopped with "Field required".
- **Placeholder `change-me`:** stopped with "Value should have at least 32 items".

## 0.4 Main docs (2026-12-28): PASSED, except `git clone`

**Why:** instructions that don't work are worse than none.

- **README steps in a clean copy:** installed, made a key, started the server. `/health` and `/docs` both gave status 200, and 5 tests passed.
- **Links:** 6 links between our documents checked, 0 broken.
- **Secrets:** no publishable file contains the real key or a personal email.
- **Not tested at the time:** the `git clone` step, because the repo wasn't on GitHub. It passed in 0.5, below.

## 0.5 Publish to GitHub (2026-12-28): PASSED

**Why:** a public repo should work for a stranger and reveal nothing private.

```bash
git clone https://github.com/harshhrathoree/dpdpshield.git
cd dpdpshield
uv sync --locked
uv run pytest
```

- **Before publishing:** searched the whole git history. It had no real key, no personal email, no `.env` and no session notes.
- **Fresh clone without logging in:** installed, and 5 tests passed.
- **Public pages:** the repo, README and architecture pages gave status 200. `.env` gave 404, meaning it isn't there.
- **GitHub secret scanning and push protection:** both on. They help catch known kinds of keys, but may not recognise our own `SHIELD_API_KEY`.

## 1.1 Aadhaar checksum (2026-12-28): PASSED

**Why:** if the formula is wrong, we would miss real Aadhaar numbers and make wrong test data.

```bash
uv run pytest tests/test_checksum.py -v
```

- **Result:** all tests passed (30 in the whole project).
- **Compared with another library:** 100,000 random numbers checked against `python-stdnum`, with 0 differences. We used it only for this check; the project doesn't depend on it.
- **How much it filters:** 10.0% of those random 12-digit numbers passed the checksum, so it rules out about 9 in 10.
- **Do the tests catch mistakes?** We changed every table entry to every wrong value, 1,620 changes in all.
  - First version of the tests: 931 changes went unnoticed, because one example number uses only part of the tables.
  - After adding 13 numbers that use every entry, and checking all ten last digits: 0 unnoticed.

## 1.2 Fake values and answer key (2026-12-28): PASSED

**Why:** if the answer key is wrong, every later score is wrong.

```bash
uv run pytest tests/test_fill_values.py -v
```

- **Result:** all tests passed (67 in the whole project). Every type and style is tried 200 times.
- **First run:** 2 tests failed. The code was right; the test did not expect Hindi digits. We fixed the test.
- **Same exam everywhere:** Python 3.11, 3.12 and 3.15 gave identical output for 500 message IDs. We checked this before changing the `messy` style from groups of 1-5 to groups of 2-5.
- **Do the tests catch mistakes?** We broke the code in 10 ways in temporary copies, such as shifting an answer by one character. All 10 were caught.

## 1.3 Practice messages (2026-12-28): PASSED

**Why:** an unbalanced set can hide a weak spot, such as having only two IFSC codes.

```bash
uv run pytest tests/test_messages.py -v
uv run python -m eval.fill_values eval/messages_dev.jsonl    # read them yourself
```

- **Result:** all tests passed (72 in the whole project).
- **Values:** 79 in total: Aadhaar 16, PAN 12, phone 17, UPI 11, bank account 13, IFSC 10.
- **Languages:** 53 Hinglish, 7 Hindi script, 15 English.
- **Nothing to mask:** 15 messages. **Styles:** every typing style is used at least once.
- **Not checked by a test:** whether the messages sound natural. A person has to judge that.

## 1.4 The exam (2026-12-28): PASSED and frozen

**Why:** the final score is only honest if the exam doesn't change and we never tune on it.

```bash
uv run pytest tests/test_messages.py -v
```

| | Hinglish and Hindi | English |
|---|---|---|
| Messages | 300 (265 + 35) | 60 |
| Nothing to mask | 56 | 10 |
| Aadhaar | 50 | 11 |
| PAN | 52 | 11 |
| Phone | 54 | 11 |
| UPI | 51 | 10 |
| Bank account | 52 | 11 |
| IFSC | 52 | 10 |

- **Who wrote them:** 70 by the project owner, 290 by an AI assistant. The `author` field on each message says which.
- **Shared with the practice set:** none. **Repeats:** none.
- **Does freezing work?** In temporary copies we changed one letter of a message, then the way fake values are made. `test_exam_is_frozen` failed both times, as it should.

## 2.1 PAN and IFSC (2026-12-28): PASSED

**Why:** a missed PAN would be sent to the LLM, and a false match hides words the LLM needs.

```bash
uv run pytest tests/test_detectors.py -v
```

- **Result:** all tests passed (118 in the whole project).
- **Practice messages:** found 12 of 12 PANs and 10 of 10 IFSCs, with 0 false matches. This is not a final score: we can see these messages while building. The exam was not used.
- **Do the tests catch mistakes?** We broke the detector in 19 ways in a temporary copy.
  - First version of the tests: 5 real gaps. For example, the joined part could break unnoticed, because the spaced part also matched the same examples.
  - After adding tests for them: all 19 caught.
- **Speed:** messages of 200,000 characters, made to be awkward, took less than 0.1 seconds.

**Known limits, seen when we tried them**

| Text | What happens |
|---|---|
| `abcpk 1234 f` | Missed: small letters with gaps |
| `SBINO123456` | Missed: the letter O typed instead of zero |
| `TOTAL 5000 H` | Wrongly found as a PAN |
| `kumar1990k@okaxis` | `kumar1990k` is wrongly found as a PAN. Subtask 2.6 deals with overlaps like this |

## 2.2 Aadhaar (2026-12-28): PASSED, with one known false match

**Why:** Aadhaar is the most sensitive number we handle, and many order numbers also have 12 digits.

```bash
uv run pytest tests/test_detectors.py -v
```

- **Result:** all tests passed (145 in the whole project).
- **Practice messages:** found 16 of 16 Aadhaar numbers, and still 12 of 12 PANs and 10 of 10 IFSCs. This is not a final score. The exam was not used.
- **One false match:** in `dev-036`, the last 12 digits of a 16-digit bank account pass the checksum by luck. The test skips matches inside a value we can't detect yet, so it does not fail on this. The skipping ends by itself when all six types are built.
- **How often does luck fool the checksum?** We tried 100,000 random numbers of each kind, with no Aadhaar word nearby:
  - 12-digit numbers: 8.0% were taken for an Aadhaar.
  - 16-digit numbers in groups of four: 15.3%, because there are more places to start.
- **Do the tests catch mistakes?** We broke the whole detector in 40 ways in a temporary copy. All 40 were caught.
- **Speed:** messages of 200,000 characters, made to be awkward, took less than 1 second.

**Known limits, seen when we tried them**

| Text | What happens |
|---|---|
| `aadhar 23456789012` | Missed: one digit left out |
| `aadhar 2345.6789.0124` | Missed: dots between the groups |
| `aadhar nahi mila, order 784512369012` | The order number is wrongly found as an Aadhaar |
| `91 98765 43210 aadhar` | A phone number without the `+` is wrongly found as an Aadhaar |

## 2.3 Phone (2026-12-28): PASSED, with known false matches

**Why:** a phone number leads straight to a person, and people type it in many ways.

```bash
uv run pytest tests/test_detectors.py -v
```

- **Result:** all tests passed (179 in the whole project).
- **Practice messages:** found 17 of 17 phone numbers, and still every Aadhaar (16), PAN (12) and IFSC (10). This is not a final score. The exam was not used.
- **Five false matches**, all inside a value we can't detect yet, so the test skips them:
  - `dev-029`, `dev-033`, `dev-069`: a UPI ID made from a phone number.
  - `dev-036`, `dev-039`: part of a bank account.
- **An overlap we leave for 2.6:** in "kyc 2345 6789 0124 15 din se", the Aadhaar is found, but `6789 0124 15` is also found as a phone number.
- **Do the tests catch mistakes?** We broke the whole detector in many ways in temporary copies.
  - First run: 3 changes went unnoticed. Two showed that parts of the pattern did nothing, so we removed those parts. One was a missing test, which we added.
  - Second run: all 62 caught.
- **Speed:** messages of 200,000 characters, made to be awkward, took less than 2 seconds.

**Known limits, seen when we tried them**

| Text | What happens |
|---|---|
| `amount 85000 98765 43210` | Finds `85000 98765`, so the last 5 digits of the phone number stay visible |
| `98765.43210` | Missed: a dot between the groups |
| `022 2345 6789` | Missed: a landline. We only look for mobile numbers |
| `order 8524163097` | The order number is wrongly found as a phone number |

## 2.4 UPI ID (2026-12-28): PASSED, with known false matches

**Why:** a UPI ID often contains a person's name or phone number.

```bash
uv run pytest tests/test_detectors.py -v
```

- **Result:** all tests passed (230 in the whole project).
- **Practice messages:** found 11 of 11 UPI IDs, and still every Aadhaar (16), PAN (12), phone (17) and IFSC (10). The 2 emails were left alone. This is not a final score. The exam was not used.
- **The same five false matches as in 2.3**, all part of a longer value: a phone number inside a UPI ID (3) and part of a bank account (2). The practice test skips a match that is only part of a correct answer. Subtask 2.6 should remove the need for that.
- **Do the tests catch mistakes?** We broke the whole detector in 83 ways in temporary copies.
  - First useful run: 3 went unnoticed. One test read the detector's own list of handles, so it could not notice a missing one. One example was too weak. One piece only affects speed, and nothing tested speed.
  - After fixing the tests: all 83 caught.
- **Speed:** we added a test with awkward messages of 20,000 characters. With the protecting piece removed, a message of 100,000 characters was still not finished after about 4 minutes. With it, the slowest took about 1 second.

**Known limits, seen when we tried them**

| Text | What happens |
|---|---|
| `kavita49 @ybl` | Missed: a space only before the @. "follow @paytm" has the same shape |
| `kavita49 @ newbank` | Missed: spaces, and a handle that is not on our list |
| `paisa nikala @ sbi atm se` | `nikala @ sbi` is wrongly found as a UPI ID |
| `Neha@home` | Wrongly found as a UPI ID |

## 2.5 Bank account (2026-12-28): PASSED, with known false matches

**Why:** this is the last of the six types, and the hardest, because nothing in the number itself says what it is.

```bash
uv run pytest tests/test_detectors.py -v
```

- **Result:** all tests passed (272 in the whole project).
- **Practice messages:** found 13 of 13 accounts. All 79 values of all six types are now found. This is not a final score: we built the detector while looking at these messages. The exam was not used.
- **Seven extra matches**, all on top of a correct answer. The practice test skips them until 2.6 chooses between overlapping matches:
  - `dev-029`, `dev-033`, `dev-069`: a phone number inside a UPI ID.
  - `dev-036`, `dev-039`: an Aadhaar and a phone number inside a bank account.
  - `dev-046`, `dev-048`: a phone number is also found as an account, because an account word is close by.
- **A mistake the tests caught:** our first pattern for short forms such as "acct" also accepted the English word "act".
- **Do the tests catch mistakes?** We broke the whole detector in 116 ways in temporary copies. After adding a missing test, 114 were caught. The other 2 don't change what the detector finds, because another part of the code makes the same check.
- **Speed:** messages of 200,000 characters, made to be awkward, took about 1 second or less.

**Known limits, seen when we tried them**

| Text | What happens |
|---|---|
| `93453372310 me paise nahi aaye` | Missed: no clue close by |
| `a/c 1234.5678.9012` | Missed: dots between the groups |
| `a/c 1234 5678 9012 3456 2 din se` | The `2` of "2 din" (2 days) is hidden too |
| `ac kharab hai, order 784512369012` | The order number is wrongly found, although "ac" means air conditioner here |

## 2.6 Overlapping matches (2026-12-28): PASSED

**Why:** two matches on the same digits can't both be swapped for a label, and leftover digits would leak.

```bash
uv run pytest tests/test_detectors.py -v
```

- **Result:** all tests passed.
- **Practice messages:** the seven extra matches are gone. The test now demands exactly the answer key: every value, the right place, and nothing else. It skips nothing any more.
- **Random messages:** about 300,000 messages made of random pieces. Matches never overlapped, and no digit or letter of any possible match stayed visible.
- **Do the tests catch mistakes?** We broke the new step in 14 ways. After adding examples, 13 were caught. The last one is a safety line that made no difference in any random message we tried. We keep it, because it guarantees that matches can't overlap.

## 2.7 Mask values with labels (2026-12-28): PASSED

**Why:** this is the step that keeps PII away from the LLM.

```bash
uv run pytest tests/test_masking.py -v
```

- **Result:** all tests passed (295 in the whole project).
- **Practice messages:** after masking, none of the 79 values is visible in its message.
- **Do the tests catch mistakes?** We broke the masking code in 7 ways in a temporary copy. All 7 were caught.
- **A speed problem we fixed:** the first version counted from 1 for every new label. A message with 2,000 PANs took 0.62 seconds, and twice the values took about four times as long. It now takes 0.02 seconds.

## 2.8 Restore values in replies (2026-12-28): PASSED

**Why:** the user should see a normal answer, with their own numbers in it.

```bash
uv run pytest tests/test_masking.py -v
```

- **Result:** all tests passed (310 in the whole project).
- **There and back:** we masked all 75 practice messages together and restored them. Every message came back exactly as it was.
- **Do the tests catch mistakes?** We broke the code in 15 ways in a temporary copy. All 15 were caught.
- **A crash we prevented:** Python refuses to read a number with more than 4,300 digits, so a label like `[PAN_999...]` could have stopped the app. Labels now have at most 6 digits.
- **Not tested yet:** a real LLM. We wrote the replies ourselves. How often a real LLM changes a label is still unknown (Phase 3).

## 2.9 Measure and fix misses (2026-12-28): PASSED

**Why:** a detector is only as good as its measured score, and we already knew about some leaks.

```bash
uv run python -m eval.score eval/messages_dev.jsonl
uv run pytest
```

- **Result:** 344 tests passed.
- **Practice messages:** 100% hidden, 100% recall and 100% precision, for every type and both language groups. **This is not the final score.** We built the detector while looking at these messages. The exam was not used.
- **The same messages with new random values:** we refilled the 75 templates 200 times, which gives 15,000 messages.
  - First run: nothing leaked, but 47 of 2,600 bank accounts (1.8%) were labelled as Aadhaar.
  - After decision 40: no mistakes. The sentences are still the ones we tuned on, so this only shows that lucky or unlucky numbers don't change the result.
- **Leaks we fixed:** a PAN in small letters with gaps near the word "pan", `kavita49 @ybl`, one dot between groups in an Aadhaar or phone number, and an Aadhaar with one digit missing or added near the word "aadhaar".
- **Random messages:** about 120,000. No overlaps, and nothing left visible.
- **Do the tests catch mistakes?** We broke the detector in 149 ways. Seven went unnoticed. Two were harmless leftovers from 2.5, one was the safety line from 2.6, and four showed weak examples, which we replaced. After the last code change we repeated the 64 breakages it could affect, and all were caught except the safety line.
- **Speed:** the most awkward message of 100,000 characters took about 2 seconds. The time grows in step with the length. Phase 3 should limit how long a request may be.

**Limits that remain after Phase 2**

| Text | What happens |
|---|---|
| `93453372310 me paise nahi aaye` | Leak: an account number with no clue close by |
| `2345 6789 0123 mera number` | Leak: a mistyped Aadhaar without the word "aadhaar" |
| `kavita49 @ newbank` | Leak: spaces, and a handle that is not on our list |
| `98765/43210`, or a line break or special space inside a number | Leak: we only join digits across normal spaces, dashes and single dots |
| `a/c 1234.5678.9012` | Leak: dots in an account number |
| `SBINO123456` | Missed: the letter O typed instead of zero |
| `pan card march 2026 k baad` | `march 2026 k` is wrongly hidden as a PAN |
| `98765 63210 10000 bhejo` | The amount 10000 is hidden with the phone number |
| `order 8524163097` | A 10-digit order number starting with 6 to 9 is hidden as a phone number |
| `aadhar nahi mila, order 784512369012` | An order number close to the word "aadhaar" is hidden |
| `paisa nikala @ sbi atm se` | `nikala @ sbi` is wrongly hidden as a UPI ID |

## 3.1 LLM client (2026-12-28): PASSED with a pretend LLM

**Why:** this is the only place where text leaves our server.

```bash
uv run pytest tests/test_llm_client.py tests/test_config.py -v
```

- **Result:** 375 tests passed in the whole project.
- **Pretend LLM:** the tests never send a real request. They check the address, key, model and messages we send, and what happens with 6 error statuses, 3 connection problems and 8 strange replies.
- **Over a real connection:** we ran the client against a small web server on the same computer. The server received `mera pan [PAN_1] hai`, and after restoring, the user would see the real PAN. A slow server and a server that is off both gave a clear error.
- **Without the developer libraries:** the app still loads, so `httpx2` is now in the right list.
- **Do the tests catch mistakes?** We broke the code in 24 ways. Three went unnoticed at first. Two showed that a line of our code did nothing, so we removed it. For the third we added a check, and it is now caught.
- **Not tested yet:** a real LLM provider (3.6).

## 3.2 `POST /v1/chat/completions` (2026-12-28): PASSED with a pretend LLM

**Why:** this is the first time all the parts work together.

```bash
uv run pytest tests/test_main.py -v
```

- **Result:** 389 tests passed in the whole project.
- **Practice messages:** all 75 sent through the server. None of their values reached the pretend LLM.
- **If masking fails:** the LLM is not called.
- **With a real server and OpenAI's own Python library:** the app got its real PAN and phone number back, and the pretend LLM saw only `[PAN_1]` and `[PHONE_1]`.
- **200 requests, 50 at a time, each with a different PAN:** all 200 got their own PAN back.
- **Do the tests catch mistakes?** We broke the code in 11 ways. 10 were caught. The last one showed that a piece of our code did nothing, so we removed it.
- **Not safe to put online yet:** the server doesn't check the API key (3.3), silently ignores fields it doesn't know (3.4), and answers an LLM failure with a plain "Internal Server Error" (3.5).

## 3.3 API key check (2026-12-28): PASSED

**Why:** without it, anyone who finds the server could use it, and we would pay for their LLM calls.

```bash
uv run pytest tests/test_main.py -v
```

- **Result:** 402 tests passed in the whole project.
- **Wrong keys:** 11 kinds were refused with 401, such as a missing header, one letter too few, one too many, and a key with the letter é. Neither the masking nor the LLM was called.
- **With a real server and OpenAI's own library:** the right key worked, a wrong key gave 401, and the pretend LLM was called only once. The key was not in the server log.
- **Do the tests catch mistakes?** We broke the code in 12 ways in a temporary copy. All 12 were caught.
- **Good to know:** a request that is not valid JSON gets 422 even without a key, because FastAPI reads the text first. The answer reveals nothing, and the LLM is not called.
- **Not covered:** nothing limits how many keys someone may try. A random key of 43 characters can't be guessed in practice.

## 3.4 Refuse anything we can't mask safely (2026-12-28): PASSED

**Why:** we should say no clearly instead of ignoring something, or letting it through unmasked.

```bash
uv run pytest tests/test_main.py tests/test_masking.py tests/test_detectors.py -v
```

- **Result:** 453 tests passed in the whole project. The practice score didn't change.
- **Refused without calling the LLM:** unknown fields (422) and requests over 100,000 bytes (413).

**Two leaks we found and fixed:**

| Message | Before | Now |
|---|---|---|
| `mera account 12345678901 hai`, then `12345678901 galat hai kya?` | The second number was visible | Both are `[ACCOUNT_1]` |
| `98765 43210` with a non-breaking space, a long dash or an invisible character in the gap | Visible | `[PHONE_1]` |

- **With a real server and OpenAI's own library:** the pretend LLM saw only labels in both cases, and the server log had no PII.
- **Random requests:** in 60,494 requests built from random pieces, no value we had found stayed visible anywhere, and restoring always gave back the same text.
- **Do the tests catch mistakes?** We broke the code in 27 ways. Five went unnoticed at first. We added tests for four. The fifth showed that a condition wasn't needed, so we removed it.
- **Speed:** 100,000 awkward characters took 2.13 seconds, and 100,000 ordinary ones 0.08.

**Still not covered:**

| Case | What happens |
|---|---|
| A number split over two lines, or by a tab | Not found |
| An account number with no clue anywhere in the request | Not found |
| Names, addresses and dates of birth | Not looked for |
| A refused request | The 422 answer repeats the refused part to the app that sent it. 3.5 looks at this |

## 3.5 Clear errors, with no PII in server logs (2026-12-28): PASSED

**Why:** logs are often copied, shared and kept for a long time, so PII must never get in.

```bash
uv run pytest tests/test_main.py -v
```

- **Result:** 456 tests passed in the whole project.
- **With a real server:** we caused 11 kinds of failure, most with a made-up PAN in them. Before, 3 lines of the log had PII. Now there are none.

| What goes wrong | The app gets |
|---|---|
| The LLM fails, is too slow or can't be reached | 502 and the reason |
| Our own code crashes | 500, "Something went wrong in DPDP Shield" |
| The request has the wrong form | 422, with what is wrong and where, but not the content |
| The request is too big | 413 |
| The API key is missing or wrong | 401 |

- **Still working with the new code around every request:** 200 requests, 50 at a time, all got their own PAN back.
- **Do the tests catch mistakes?** We broke the code in 16 ways. One went unnoticed at first, so we made a test stricter. Now all are caught.

**Good to know:**

- The name of an unknown field is repeated to the app that sent it, because the app needs to know which one to remove. It isn't logged.
- Broken text, such as half an emoji, gives 500 instead of 422. Nothing is sent to the LLM.
- We switch off the request log of Uvicorn, our web server. Another server or proxy in front of this one may keep its own log with full addresses.

## 3.6 One real LLM call (2026-12-28): PASSED

**Why:** a pretend LLM does what we tell it to. Only a real one shows whether labels survive.

Start the server in one terminal:

```bash
uv run uvicorn shield.main:app
```

Send a made-up message from another one. This is a real call to the LLM in your `.env`. (Since 4.4 this needs consent and two more headers. The README has the current commands.)

```bash
curl -s localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer $(grep '^SHIELD_API_KEY=' .env | cut -d= -f2-)" \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Mera account 12345678901 hai. Bank ko 2 line ka complaint likh do ki paise nahi aaye, account number ke saath."}]}'
```

We sent 8 made-up messages to Groq (`openai/gpt-oss-120b`) through the real server and OpenAI's library, and recorded what was sent.

- **Real values sent to Groq:** none, in all 8 messages.
- **Labels in the replies:** 6 replies used them, and the user got every real value back.
- **PII in the server log:** none.
- **A wrong Groq key:** the app gets 502, "The LLM answered with status 401".

**What surprised us:** the model refused 2 of the 8 messages. Both only asked it to repeat a PAN or an Aadhaar. With a system message saying that words such as `[PAN_1]` are placeholders, it answered both. Realistic tasks, such as writing a letter to the bank, worked without that note. We tried each message only once, so this is a hint and not a measurement.

**Not measured yet:** how often a real LLM copies a label wrongly. 8 messages are too few to say.

## 4.1 Postgres with Docker Compose (2026-12-28): PASSED

**Why:** consent and the call log must still be there after a restart.

```bash
docker compose up -d --wait postgres         # the real database
docker compose up -d --wait postgres-test    # the one for tests
docker compose ps
```

- **Expected:** both services show `(healthy)`, on ports 5435 and 5436 of this computer only.
- **After removing and starting the containers again:** a row in the real database was still there. The test database was empty.
- **Without `POSTGRES_PASSWORD` in `.env`:** Docker refuses to start and says which setting is missing.

## 4.2 Tables, connection pool, `GET /ready` (2026-12-28): PASSED

**Why:** the app must notice a missing database, and recover when it comes back.

```bash
docker compose up -d --wait postgres-test
uv run pytest tests/test_database.py -v
```

- **Result:** 464 tests passed in the whole project. From now on, tests need the test database.

With the real server, we stopped and started Postgres:

| Situation | `/health` | `/ready` |
|---|---|---|
| Postgres is running | 200 | 200 |
| Postgres is stopped | 200 | 503 after 5 seconds, "The database is not available" |
| Postgres is back | 200 | 200, without restarting the app |

- **Starting with a wrong password:** the app stops after about 6 seconds. The log says "password authentication failed", without the password.

## 4.3 Give and withdraw consent (2026-12-28): PASSED

**Why:** everything that follows depends on knowing who agreed to what.

```bash
uv run pytest tests/test_consent.py -v
```

- **Result:** 498 tests passed in the whole project.
- **Consent counts only** for the same user and the same purpose. Giving it twice, or 40 times at the same moment, saves one row.
- **History:** withdrawing keeps the row and adds the time. Agreeing again makes a new row.
- **Do the tests catch mistakes?** We broke the code in 15 ways. Three went unnoticed at first, so we added exact examples. Now all are caught.

**Which user IDs are refused?** We measured 40,000 random IDs of each kind:

| Kind of ID | Refused because it looks like PII |
|---|---|
| UUID, with or without dashes | None. IDs of 32 or more characters skip the check |
| Letters and digits, 8 to 21 characters | 0 to 19, so at most 0.05% |
| Only digits, 6, 8 or 19 of them | None |
| Only digits, 10 of them | 17,832 (45%) |
| Only digits, 12 of them | 3,753 (9%) |

## 4.4 Block calls without consent (2026-12-28): PASSED

**Why:** this is the main promise of the project: no consent, no LLM call.

```bash
uv run pytest tests/test_main.py -v
```

- **Result:** 505 tests passed in the whole project.

With the real server, OpenAI's own library and a pretend LLM:

| Situation | The app gets | LLM called? |
|---|---|---|
| No `X-User-Id` or `X-Purpose` | 422 | No |
| The user never agreed | 403 | No |
| The user agreed | 200 | Yes |
| The user agreed, but to another purpose | 403 | No |
| The user withdrew consent | 403 | No |
| Postgres is switched off | 503 | No |
| Postgres is back | 200 | Yes |

- **The server log** had no PII and no user ID.
- **Do the tests catch mistakes?** We broke the code in 7 ways. All were caught.

## 4.5 Log every call and its purpose (2026-12-28): PASSED

**Why:** when a user asks "who used my data, and why?", there must be an answer.

```bash
uv run pytest tests/test_main.py -v
```

To see the log of your own database:

```bash
docker compose exec postgres psql -U shield -c "SELECT * FROM calls ORDER BY id DESC LIMIT 10"
```

- **Result:** 511 tests passed in the whole project.
- **Every request with the right form is recorded,** also a refused one (`no_consent`) and a failed one (`llm_failed`).
- **The row exists before the LLM is called.** The pretend LLM looked into the database and found it there.
- **A crash during a call:** we killed the server while the LLM was answering. The row stayed as `started`.
- **200 requests, 50 at a time:** all got their own PAN back, in 0.8 seconds, with a pretend LLM that takes 0.05 seconds.
- **Do the tests catch mistakes?** We broke the code in 13 ways. One went unnoticed at first, so we made a test stricter. Now all are caught.

## 4.6 Prove no PII is stored (2026-12-28): PASSED on the second try

**Why:** "we don't save it" is a promise. This checks it.

```bash
uv run pytest tests/test_no_pii_stored.py -v
```

- **Result:** 513 tests passed in the whole project.
- **The test** sends all 75 practice messages three times: before the user agrees, while they agree, and after they withdraw. Then it reads every row of every table. No value and no message is in there.
- **A guard for later:** a test lists all columns. Adding one makes it fail, so nobody adds a place for PII without thinking about it.

We also ran the real server and searched places that a test doesn't reach. We looked for 354 texts: every value and message of the practice set, and 201 more made-up PANs.

| Place | Found | User ID there? |
|---|---|---|
| All tables, as an SQL dump | 0 | Yes, by design |
| Postgres's raw files (66 MB) | 0 | Yes |
| Postgres's own log | 0 | No |
| Our server log | 0 | No |

- **First try, failed:** the raw files held 79 of the texts. They came from our own experiment: minutes before, we had broken the code on purpose so that it saved real values. With a fresh database, the same run found none.
- **Can this search find anything?** We saved one made-up PAN and deleted it again. The search still found it in the raw files.

**Important for Phase 5:** deleting a row doesn't remove it from Postgres's raw files straight away. An erased user ID can stay there for a while.

## 5.1 Check the log retention rule (2026-12-28): DONE

**Why:** the law might forbid the erasure that we planned.

- **How:** we downloaded the Act and the Rules from meity.gov.in and read the English text. Articles about them disagreed on the dates, so we didn't rely on those.
- **Result:** from about May 2027, logs must be kept for at least one year, even if the user deletes their account. Decision 68 has the rules, the links and what we chose.
- **Not checked:** we aren't lawyers. How the right to erasure and the one-year rule fit together is still being debated.

## 5.2 `DELETE /users` (2026-12-28): PASSED

**Why:** one call must remove everything about one user, and nothing about anyone else.

```bash
uv run pytest tests/test_erasure.py -v
```

- **Result:** 522 tests passed in the whole project.
- **A gap from Phase 4, now closed:** if a user was erased while we masked their message, the LLM was still called, and a new row appeared. The test failed before the fix and passes now.
- **All or nothing:** if one table can't be cleaned, the other one keeps its rows too.
- **Speed:** in a table with 2 million calls, erasing one user took 235 ms without an index and 1 ms with one. This was the test database, which lives in memory.
- **Do the tests catch mistakes?** We broke the code in 10 ways. One went unnoticed at first, so we made a test stricter. Now all are caught.

## 5.3 Erasure receipt (2026-12-28): PASSED

**Why:** the app needs something to show the user, and we need to know that an erasure happened, without knowing whose.

```bash
uv run pytest tests/test_erasure.py -v
```

- **Result:** 525 tests passed in the whole project.
- **No receipt, no erasure:** if the receipt can't be saved, nothing is deleted.
- **A mistake in our test:** it compared the receipt's time with the computer's clock, and failed once. The database's clock can differ by some milliseconds. Now the test asks the database for the time.
- **Do the tests catch mistakes?** We broke the code in 6 ways, for example by adding a user ID to the receipts table. All were caught.

## 5.4 Prove the user is gone (2026-12-28): PASSED, with two limits

**Why:** "deleted" should mean that nobody can find the user again.

```bash
uv run pytest tests/test_no_pii_stored.py -v
```

- **Result:** 526 tests passed in the whole project.
- **The test** erases a user who has 225 calls, and then reads every row of every table, also of tables that we add later. The user ID is nowhere. Another user is still there.

**On the real server, during heavy traffic.** Two users sent 100 requests each, together 41 at a time, and we erased one of them in the middle. We did this 8 times, each time at another moment:

| Question | Result |
|---|---|
| Was an allowed call of the erased user left behind? | No, in none of the 8 rounds |
| Did a message reach the LLM after the erasure had answered? | No |
| Did the other user lose anything? | No, 800 of 800 requests were answered |

**Limit 1: stop first, then erase.** Requests that arrive after the erasure are refused, but each refusal is recorded with the user ID. In the last round that made 17 new rows. A second erasure removed them.

**Limit 2: Postgres's raw files.** We searched all files of the database for the erased ID:

| When | Tables and indexes | Journal (WAL) |
|---|---|---|
| Right after erasing | 0 files | 1 file |
| After `VACUUM` | 4 files | 1 file |
| After `VACUUM FULL` | 0 files | 1 file |
| After a lot more writing | 0 files | 0 files |

- The first 0 only means that Postgres hadn't written the tables to disk yet.
- An SQL dump, Postgres's own log and our server log didn't contain the ID at any point we checked, which was right after erasing.
- Someone who can read the raw files could find the ID until Postgres overwrites it. The commands to clean the tables are in the Phase 5 guide.

## 6.1 The exam (2026-12-28): target reached, but bank accounts are weak

**Why:** the practice score of 100% proves little, because we built the detector on those messages. These 360 are new to it.

```bash
uv run python -m eval.score eval/messages_test.jsonl
```

- **Run once,** with the detector of commit `d942615`, unchanged. The rules were committed first (decision 72).
- **Hidden:** no letter or digit of the value stays visible, even if the label is wrong. This is what protects the user.
- **Recall:** found in exactly the right place, with the right label.
- **Precision:** of everything we masked, how much was right.

**Hinglish and Hindi: 300 messages**

| Type | Values | Hidden | Recall | Precision |
|---|---|---|---|---|
| AADHAAR | 50 | 100.0% | 98.0% | 98.0% |
| PAN | 52 | 100.0% | 98.1% | 98.1% |
| PHONE | 54 | 100.0% | 100.0% | 96.4% |
| UPI | 51 | 100.0% | 100.0% | 100.0% |
| ACCOUNT | 52 | 80.8% | 78.8% | 97.6% |
| IFSC | 52 | 100.0% | 100.0% | 98.1% |

**English: 60 messages**

| Type | Values | Hidden | Recall | Precision |
|---|---|---|---|---|
| AADHAAR | 11 | 100.0% | 100.0% | 100.0% |
| PAN | 11 | 100.0% | 100.0% | 100.0% |
| PHONE | 11 | 100.0% | 100.0% | 91.7% |
| UPI | 10 | 100.0% | 100.0% | 100.0% |
| ACCOUNT | 11 | 72.7% | 72.7% | 100.0% |
| IFSC | 10 | 100.0% | 100.0% | 100.0% |

**Target: 97% recall on Aadhaar, PAN and UPI, in both groups. Reached.** The lowest of the six numbers is 98.0%.

**Bank accounts:** 13 of 63 leaked, in both groups together. We had no target for them, but this is a real weakness.

**By language and by author**

**Only Hinglish: 265 messages**

| Type | Values | Hidden | Recall | Precision |
|---|---|---|---|---|
| AADHAAR | 44 | 100.0% | 97.7% | 97.7% |
| PAN | 45 | 100.0% | 97.8% | 97.8% |
| PHONE | 47 | 100.0% | 100.0% | 95.9% |
| UPI | 45 | 100.0% | 100.0% | 100.0% |
| ACCOUNT | 47 | 78.7% | 76.6% | 97.3% |
| IFSC | 46 | 100.0% | 100.0% | 97.9% |

**Only Hindi: 35 messages**

| Type | Values | Hidden | Recall | Precision |
|---|---|---|---|---|
| AADHAAR | 6 | 100.0% | 100.0% | 100.0% |
| PAN | 7 | 100.0% | 100.0% | 100.0% |
| PHONE | 7 | 100.0% | 100.0% | 100.0% |
| UPI | 6 | 100.0% | 100.0% | 100.0% |
| ACCOUNT | 5 | 100.0% | 100.0% | 100.0% |
| IFSC | 6 | 100.0% | 100.0% | 100.0% |

**Written by the AI: 290 messages**

| Type | Values | Hidden | Recall | Precision |
|---|---|---|---|---|
| AADHAAR | 52 | 100.0% | 98.1% | 98.1% |
| PAN | 59 | 100.0% | 98.3% | 98.3% |
| PHONE | 53 | 100.0% | 100.0% | 94.6% |
| UPI | 51 | 100.0% | 100.0% | 100.0% |
| ACCOUNT | 52 | 90.4% | 88.5% | 97.9% |
| IFSC | 55 | 100.0% | 100.0% | 98.2% |

**Written by the owner: 70 messages**

| Type | Values | Hidden | Recall | Precision |
|---|---|---|---|---|
| AADHAAR | 9 | 100.0% | 100.0% | 100.0% |
| PAN | 4 | 100.0% | 100.0% | 100.0% |
| PHONE | 12 | 100.0% | 100.0% | 100.0% |
| UPI | 10 | 100.0% | 100.0% | 100.0% |
| ACCOUNT | 11 | 27.3% | 27.3% | 100.0% |
| IFSC | 7 | 100.0% | 100.0% | 100.0% |

- **The AI's messages were easier,** as decision 25 feared. The same AI wrote them and the detector. It found 88.5% of the accounts in its own messages, and 27.3% in the owner's (3 of 11).

**How sure are these numbers?** Not very, because the exam is small. If we could repeat it with other messages of the same kind, the true recall would probably be in this range (95% Wilson interval, all languages together):

| Type | Recall | Likely range |
|---|---|---|
| Aadhaar | 60 of 61 | 91% to 100% |
| PAN | 62 of 63 | 92% to 100% |
| Phone | 65 of 65 | 94% to 100% |
| UPI | 61 of 61 | 94% to 100% |
| Account | 49 of 63 | 66% to 86% |
| IFSC | 62 of 62 | 94% to 100% |

So we reached 97% on this exam, but we can't promise 97% on real messages.

## 6.2 Study the misses (2026-12-28): DONE

**Why:** a number says how often it fails. The messages say why.

Of the 294 messages with PII, 13 leaked. Of the 66 without PII, 3 were changed for no reason.

**The 13 leaks are all bank accounts**

| Reason | How many | Example (all values are made up) |
|---|---|---|
| No account word close by | 12 | `salary isi 272673414025239 me bhejna pls` |
| The account word is misspelled | 1 | `acount number 82325 5659 01` |

- We knew the first reason before the exam (decision 34, and the list under 2.9). The exam shows how common it is. People write "salary", "refund", "statement" or "cheque book", and not "account".
- In one of the 12, `loan wala 87195 83706 2`, the first ten digits were hidden as a phone number and the last one stayed visible.

**Wrong label, but nothing leaked: 3**

| Text | What happened |
|---|---|
| `pan no.HJGPC0539Iaur` | No space after the PAN, so the letters `JGPC0539Iau` have the shape of an IFSC |
| `fd tod ke 912134740135 me dalo` | An account number that passes the Aadhaar checksum by chance |
| `FUHHG2630U 659636078313 ... 57445535506 ICIC0794735` | An Aadhaar labelled as an account, because an IFSC is close by |

**Hidden for no reason: 3**

| Text | What happened |
|---|---|
| `coupon DIWALI2026X` | `IWALI2026X` has the shape of a PAN |
| `ticket number 8800214567`, `Ticket 9012447832` | 10-digit ticket numbers that look like mobile numbers |

**What could help in a later version** (ideas, not built and not tested):

- More clue words, such as "salary", "refund", "statement", "balance", "cheque" and "loan", and the spelling "acount".
- Hiding every number of 11 to 18 digits. That would leak less, but it would also hide order and transaction numbers.

**We didn't change the detector.** These messages are now known, so a new version needs a new exam. Otherwise its score would mean nothing.

## 6.3 Dockerfile and full Compose setup (2026-12-28): PASSED

**Why:** anyone should be able to start the project without installing Python.

```bash
docker compose up -d --build --wait
curl localhost:8000/ready
```

- **Result:** `{"status":"ready"}`. The first build took 13 seconds here, and the image is 294 MB. On another computer the first build takes longer, because Docker must download more.
- **No key in the image:** we searched all 29 parts of the image for the three secrets in `.env` and found none.
- **Less harm after a break-in:** the app runs as the user `app` and can't change its own code. pytest is not in the image.

| Situation | What happens |
|---|---|
| No `.env` | Docker stops: "Add POSTGRES_PASSWORD to .env" |
| `.env` with the placeholders | The app stops. `docker compose logs app` says which values are too short |
| `docker compose down`, then up again | Consents and calls are still there |
| Postgres is switched off | `503`, and it works again when Postgres is back |
| A real chat through Docker | The real PAN never appeared in the log |

## 6.4 Tests run on every push (2026-12-28): PASSED on the second try

**Why:** the tests must also pass on a computer that isn't ours.

- **First run on GitHub, failed:** the tests didn't even start. The action that installs uv had no fingerprint for version 0.14.0 and refused it. We compared the fingerprint in three ways (the release page, GitHub's own record, and our own calculation) and added it.
- **Second run, passed:** 528 tests, and the image was built. The whole run took 42 seconds.
- **No key on GitHub:** the workflow uses the placeholders from `.env.example`, and the tests never call a real LLM.
- **Not tested:** we didn't push a broken test to see the red cross.

To see the runs: https://github.com/harshhrathoree/dpdpshield/actions

## 7.1 Settings for a hosted database (2026-12-28): PASSED

**Why:** the demo's database is somewhere else on the internet, so the connection must be encrypted.

```bash
uv run pytest tests/test_database.py tests/test_llm_client.py tests/test_main.py -v
```

- **Result:** 532 tests passed in the whole project.
- **No silent fallback:** if encryption is switched on and the database can't encrypt, the app refuses to connect.
- **Nothing changes** for people who use Docker: all new settings are optional.

## 7.2 The demo's server part (2026-12-28): PASSED

**Why:** strangers will use this, so every promise on the page needs a test.

```bash
uv run pytest tests/test_demo.py -v
```

- **Preview:** saves nothing, sends nothing, and even works without a database.
- **Send:** only with the visitor's consent. The LLM gets exactly the text that the preview showed.
- **Visitors are kept apart:** they see and erase only their own rows.
- **No key to guess:** the proxy's addresses answer 404 on the demo.
- **Do the tests catch mistakes?** We broke the code in 9 ways. All were caught.

## 7.3 Limits, and cleanup after one day (2026-12-28): PASSED

**Why:** one busy visitor, or a bot, must not break the demo for good.

```bash
uv run pytest tests/test_demo.py -v
```

- **Result:** 558 tests passed in the whole project.
- **The daily total is strict:** with 10 turns left, 30 visitors sent at once, 8 at a time. Exactly 10 got through. The refused ones left no trace.
- **Cleanup:** the demo's rows go after a day. Older rows with another purpose stay.
- **Do the tests catch mistakes?** We broke the code in 7 ways. All were caught.

## 7.4 The page (2026-12-28): PASSED

**Why:** the page makes promises to strangers, so we checked it in real browsers and not only in the code.

```bash
uv run pytest tests/test_demo.py -v
```

To try it yourself, open http://localhost:8001 in Chrome after these commands. "Send to the AI" makes a real Groq call.

```bash
docker compose up -d --wait postgres
uv run uvicorn demo.main:app --port 8001
```

- **Result:** 565 tests passed in the whole project, 7 of them new.
- **The whole visit in two browsers:** Chrome, and WebKit (the engine of Safari), with a pretend LLM. All 15 checks passed in both. We ran them by hand, so they are not part of `uv run pytest`.
- **An attack typed as a message** (`<script>`) is shown as plain text and doesn't run.
- **Nothing leaked:** the pretend LLM got 14 messages, none with a real value. The server's log had no typed text.
- **Found and fixed:** on a phone, the column "Details hidden" was cut off.
- **Safari on your own computer** doesn't show the stored record, because it refuses our protected cookie without HTTPS. With HTTPS it worked.
- **Do the tests catch mistakes?** We broke the page in 8 ways. All were caught.
- **Not tested yet:** a real phone, and the page with real Groq answers. Both belong to 7.6.

## 7.5 Put it online (2026-12-29): PASSED

**Why:** a server on the internet has other settings, another computer and a real database, so tests on our own computer aren't enough.

```bash
curl https://dpdpshield-gateway.vercel.app/health
curl https://dpdpshield-gateway.vercel.app/demo/preview -H 'content-type: application/json' -d '{"text":"pan ABCPK1234F"}'
```

- **One whole visit with made-up data and a real Groq call:** preview, consent, answer with the real PAN put back, stored rows, erasure. After erasing, no rows were left. The answer took 0.7 seconds.
- **The database connection is encrypted** and checks who the server is. Without that, the app would not have started.
- **Nothing extra is public:** 10 addresses that must not exist, such as `/.env`, `/demo/main.py` and `/v1/chat/completions`, answer 404.
- **Vercel's log:** we sent a made-up word and searched for it. The log had our requests, but no typed text and no visitor ID. Our first search proved nothing, because it asked for a longer time than the free plan keeps.
- **Seen, not fixed yet:** Groq answered a Hinglish message in Hindi script, although we ask for the user's own script.
- **Not tested yet:** the live page in a real browser and on a phone, the wait after a quiet period, and the message at Groq's limit. All belong to 7.6.

To put a new version online: `npx vercel deploy --prod`

## 7.6 The live link (2026-12-29): PASSED

**Why:** this is what visitors get, so we tested the public link itself, with made-up data and real Groq answers.

To repeat it, open https://dpdpshield-gateway.vercel.app and make one whole visit: preview, consent, answer, stored rows, erase.

- **In Chrome and WebKit** (the engine of Safari), on a computer-sized and a phone-sized screen: all 10 checks passed in both.
- **Wrong script, fixed:** all 3 Hinglish messages were answered in Hindi script. With a clearer instruction, all 3 came back in English letters, and the English and Hindi messages stayed right. That is 5 messages, so it can still go wrong sometimes.
- **After 7 quiet minutes,** the first answer took 1.0 seconds, and the next one 0.3. Measured once. After a longer break it may take more.
- **Vercel's log:** our requests were there, but no typed text.
- **The two limit messages,** on our own computer: when Groq refuses, the page says "The AI is busy". After 90 messages in a day, it says that the limit is reached. The preview still works then.
- **All 565 automated tests passed.**
- **Not tested:** a real phone, many visitors at once on the live link, and Groq's real daily limit.

## 8.1 to 8.3 The new page (2026-12-29): PASSED

**Why:** the page now makes claims about the law and about our results, so both had to be checked, and not only the buttons.

```bash
uv run pytest tests/test_demo.py -v
```

- **Result:** 576 tests passed in the whole project, 11 of them new.
- **Live, in Chrome and WebKit,** with made-up data and real Groq answers: all 10 checks of the whole visit passed in both, without any browser error.
- **Sizes:** looked at in 390, 768 and 1280 pixels, and in dark mode. Nothing scrolls sideways.
- **The law:** we read the quoted sentences in the official documents. All 10 links on the page answered.
- **Upload:** 25 files, all of them needed. Other files, such as `/.env`, answer 404.
- **Do the tests catch mistakes?** We broke the page in 6 ways. All were caught.
- **Not tested:** a real phone, a screen reader, and how the link looks on LinkedIn.

## 9.1 and 9.2 The calmer page (2026-12-29): PASSED

**Why:** the scene at the top never stops, so we checked that it really starts again, that people can pause it, and that it shows only what the shield can do.

```bash
uv run pytest tests/test_demo.py -v
```

- **Result:** 577 tests passed in the whole project, 1 of them new: it sends the five messages of the scene to the real shield.
- **Does that test catch mistakes?** We broke the scenes in 3 ways. All were caught.
- **Endless:** on the live page in Chrome, all five messages played and the first one came again. The same in WebKit on our own computer. One round takes about a minute.
- **Pause and Play** work. With "less motion" set on the device, the scene stands still until someone presses Play.
- **The card** appears at the results, stays away from the tool and the end of the page, and doesn't return after it was closed.
- **Live, in Chrome and WebKit,** with made-up data and real Groq answers: all 10 checks of the whole visit passed in both, without any browser error.
- **Sizes:** looked at in 390, 820 and 1280 pixels, and in dark mode. Nothing scrolls sideways.
- **Contrast:** 9 pairs of text and background calculated. The lowest is 4.7 to 1; the common standard asks for 4.5.
- **Not tested:** a real phone, a screen reader, and how the link looks on LinkedIn.
