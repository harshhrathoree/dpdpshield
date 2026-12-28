# Decisions

Every important choice, why we made it, and what we rejected. Newest at the bottom.

## 1. Python with FastAPI (2026-12-28, planning)
- **Why:** short, readable code, and the most common language for AI engineering.
- **Rejected:** TypeScript with Express. It works, but Python's text and evaluation tools suit this project better.

## 2. PostgreSQL for storage (2026-12-28, planning)
- **Why:** it handles many requests at once and can serve several copies of the app.
- **Cost:** one more service to run. Docker Compose will start it for us.
- **Rejected:** SQLite. It is simpler, but suits a single small server.

## 3. Plain SQL, no ORM (2026-12-28, planning)
- An ORM is a library that hides SQL behind Python classes.
- **Why:** we have only a few small tables, and the real queries stay visible.

## 4. Our own PII detectors (2026-12-28, planning)
- PII means details that identify a person.
- **Why:** they are small enough to read and explain, and we control the Hinglish cases.
- **Rejected:** Microsoft Presidio. Its India detectors are reportedly off by default, and we found no UPI detector.

## 5. Real values stay in memory for one request (2026-12-28, planning)
- **Why:** what we never save can't leak from our database and doesn't need erasing.

## 6. Measure precision as well as recall (2026-12-28, planning)
- Recall: of all the real PII, how much did we catch?
- Precision: of everything we masked, how much was really PII?
- **Why:** masking every word would give 100% recall and be useless.

## 7. pytest for tests (2026-12-28, planning)
- **Why:** you asked for testing after every change, and pytest tests are plain functions.

## 8. Ignore secrets before the first commit (2026-12-28, subtask 0.1)
- **Why:** the repo is public, and git history keeps old files even after they are deleted.
- `.env.example` is still published. It shows which settings exist, with placeholder values only.

## 9. Private commit email (2026-12-28, subtask 0.1)
- **Why:** every commit in a public repo shows its author's email. GitHub's `noreply` address keeps the real one private and still links commits to the profile.
- It is set for this project only, with `git config --local user.email`.

## 10. uv for Python setup (2026-12-28, subtask 0.2)
- **Why:** one tool creates the environment, installs libraries and records exact versions in `uv.lock`.
- **Rejected:** pip with `requirements.txt`. It works, but needs extra tools to lock every version.

## 11. Python 3.12 (2026-12-28, subtask 0.2)
- **Why:** it was already installed, and every library we chose supports it.
- `.python-version` makes uv pick 3.12 even when a newer Python is on the computer.

## 12. httpx2, not httpx (2026-12-28, subtask 0.2)
- **Why:** FastAPI's test client now prefers `httpx2` and warns that `httpx` is deprecated. We read this in the Starlette source code; FastAPI's testing page still says `httpx`.
- It is a developer library for now. It becomes an app library in Phase 3, when we call the LLM.

## 13. Refuse to start with a missing or weak key (2026-12-28, subtask 0.3)
- **Why:** a mistake found at startup is safer than one found by a stranger calling an open proxy.
- The key needs at least 32 characters, so the template's placeholder is refused too.

## 14. Never print secrets (2026-12-28, subtask 0.3)
- **Why:** errors and logs are often copied, shared or sent to other tools.
- `SecretStr` hides the key when printed, and `hide_input_in_errors` keeps it out of error messages.

## 15. Docs separate "works today" from "planned" (2026-12-28, subtask 0.4)
- **Why:** the repo is public from the start, so readers will see it half-built. Claiming unfinished features would mislead them.

## 16. One branch and pull request per phase (2026-12-28, subtask 0.5)
- **Why:** `main` always holds finished work, and each phase can be reviewed as a whole.
- Phase 0 went straight to `main`, because there was nothing to branch from yet.

## 17. A full code guide for every phase (2026-12-28, after phase 0)
- **Why:** anyone new to the project, or to AI engineering, can learn what each piece of code does and why it is there.
- **Cost:** guides can go out of date, so each one says it shows the code as it was at the end of its phase.

## 18. Write the Verhoeff checksum ourselves (2026-12-28, subtask 1.1)
- **Why:** it is a few lines plus two fixed tables, and you can explain every step of it.
- **Rejected:** adding `python-stdnum` as a dependency. We used it once, to check that our answers match.

## 19. Test numbers that can't belong to anyone (2026-12-28, subtask 1.1)
- **Why:** a made-up Aadhaar with a correct last digit could match a real person's number by chance.
- Where a test allows it, we use numbers starting with 0 or 1, which are never given out. The main example, `2345 6789 0124`, is an obvious counting pattern.

## 20. Templates instead of hand-marked messages (2026-12-28, subtask 1.2)
- **Why:** the code knows exactly where it put each value, so the answer key can't have human mistakes. The dataset files also contain no full ID numbers.
- **Cost:** the typing styles are ones we thought of. Real people may type in ways we missed, so scores on real messages could be lower.

## 21. The message ID decides the random values (2026-12-28, subtask 1.2)
- **Why:** everyone gets the same exam, and editing one message leaves the others unchanged.

## 22. The +91 prefix is not part of the answer (2026-12-28, subtask 1.2)
- **Why:** "+91 [PHONE_1]" reveals nothing about the person. Counting it as a miss would make the score misleading.

## 23. English messages, added on top (2026-12-28, subtask 1.3)
- **Why:** real users write in both languages, and it only needs a `lang` label on each message.
- 15 English practice messages and 60 English exam messages are extra. The 300 Hinglish and Hindi exam messages stay a set of their own, with their own score.

## 24. Freeze the exam with a fingerprint (2026-12-28, subtask 1.4)
- **Why:** a test fails if any exam message or answer changes, even by one letter.
- We fingerprint the finished messages, not only the file, because a change in `fill_values.py` could also alter them.

## 25. Record who wrote each exam message (2026-12-28, subtask 1.4)
- **Why:** the AI assistant that wrote 290 of the 360 messages also writes the detector, so its messages may be easier for that detector. The 70 written by a person are a useful cross-check, and we can score them separately.

## 26. Find a PAN or IFSC even when other text touches it (2026-12-28, subtask 2.1)
- **Why:** people forget spaces ("panABCPK1234F"), and a GSTIN, the tax number of a business, contains the owner's whole PAN.
- **Cost:** a username such as `kumar1990k` has the shape of a PAN, so it is found too.

## 27. A PAN or IFSC with gaps must be in capitals (2026-12-28, subtask 2.1)
- **Why:** in small letters, ordinary Hinglish has the same shape: "total 5000 h" means "the total is 5000".
- **Cost:** we miss "abcpk 1234 f". We look at this again in 2.9.

## 28. Accept a mistyped Aadhaar when the word is close by (2026-12-28, subtask 2.2)
- **Why:** one wrong digit fails the checksum, but the other 11 digits would still reach the LLM.
- "Close by" means within 50 characters. We chose this number by judgment; in the one practice message with a mistyped Aadhaar, the word is about 30 characters away.
- **Cost:** "aadhar nahi mila, order 784512369012" hides the order number too.

## 29. Allow other numbers next to an Aadhaar (2026-12-28, subtask 2.2)
- **Why:** in "otp 4829 2345 6789 0124", refusing numbers with neighbours would miss the real Aadhaar.
- **Cost:** part of a longer number, such as a bank account written in groups, can pass by luck. Subtasks 2.5 and 2.6 will deal with this.

## 30. Treat any 10 digits starting with 6 to 9 as a phone number (2026-12-28, subtask 2.3)
- **Why:** people often send a number with no word such as "mobile" near it. A missed phone number is worse than a hidden order number.
- **Cost:** a 10-digit order number starting with 6 to 9 is hidden too.

## 31. Skip a PNR, but only right after the word "pnr" (2026-12-28, subtask 2.3)
- **Why:** a train PNR also has 10 digits, and only the word before it tells the two apart.
- **Rejected:** also skipping numbers after "order". It would miss "order 9876543210 pe call karke dena" ("deliver the order after calling 9876543210").

## 32. Accept UPI handles we don't know, but only when joined (2026-12-28, subtask 2.4)
- A handle is the part after the @, such as `okaxis`.
- **Why:** new handles keep appearing, so a list alone would miss them. With spaces around the @, an unknown word could be anything ("meeting @ office"), so there we need a known handle.
- **Cost:** `Neha@home`, perhaps a password, is found as a UPI ID.

## 33. Take the list of handles from Wikipedia (2026-12-28, subtask 2.4)
- **Why:** NPCI, which runs UPI, has an official page, but its website refused our automated request.
- **Rejected:** using only the 8 handles in `eval/fill_values.py`. The exam uses the same 8, so the detector would look better than it is.
- **Cost:** the list may be incomplete. Compare it with NPCI's page by hand before the release.

## 34. An account number needs a clue close by (2026-12-28, subtask 2.5)
- **Why:** it has no checksum and no fixed length, so the digits alone prove nothing. Without a clue, every order or transaction number would be hidden.
- The clue is an account word, or an IFSC, within 50 characters. People often send an account and an IFSC with no other words.
- **Cost:** an account number sent alone is missed.

## 35. Accept 9 to 18 digits (2026-12-28, subtask 2.5)
- **Why:** several banks and payment companies give this range. We found no official rule: an old RBI committee report says each bank chooses its own length.
- For numbers typed in groups there is no upper limit. Hiding a few digits too many is better than leaving some visible.

## 36. The longer match wins, and leftovers are hidden (2026-12-28, subtask 2.6)
- **Why:** a UPI ID beats the phone number inside it. In "85000 98765 43210" we can't tell which 10 digits are the phone number, so we hide all of it.
- In a tie, the more certain type wins: a passed checksum or a fixed shape beats a word close by.
- **Cost:** a number next to PII is sometimes hidden too, such as the 15 in "2345 6789 0124 15 din".
- **Cost:** a 10-digit account number starting with 6 to 9 is labelled as a phone number. It is still hidden.

## 37. Mask all messages of a request together (2026-12-28, subtask 2.7)
- **Why:** the same value gets the same label everywhere, so the LLM can tell that two messages are about the same PAN.
- "Same" means typed the same way. `2345 6789 0124` and `234567890124` get two labels, so that each one is restored exactly as it was typed.
- If a user typed `[PAN_1]` themselves, we skip that label. Otherwise the reply could put a real PAN where they only wrote those letters.

## 38. Accept labels the LLM copied slightly wrong (2026-12-28, subtask 2.8)
- `[pan_1]`, `[PAN 1]` and `PAN_1` all count as `[PAN_1]`. Otherwise the user would see a label instead of their own number.
- **Rejected:** "PAN 1" without brackets, because it could be ordinary text.
- A label we never gave out stays as it is. Guessing could show the wrong person's data.

## 39. Score "hidden" as well as recall (2026-12-28, subtask 2.9)
- Recall counts a value only if the type and the place are exactly right. "Hidden" asks only whether any letter or digit stayed visible.
- **Why:** an account labelled as a phone number is a mistake, but not a leak. One number for both would mix up two different problems.

## 40. An account word beats a lucky checksum (2026-12-28, subtask 2.9)
- An Aadhaar has two clues: the checksum and the word "aadhaar" close by. With both, it wins a tie. With only one, an account word close by wins.
- **Why:** 1.8% of the bank accounts in our refilled practice messages were labelled as Aadhaar, because 12-digit account numbers sometimes pass the checksum by luck.
- **Cost:** a real Aadhaar next to the word "account", without the word "aadhaar", is labelled as an account. It is still hidden.

## 41. Fix four known leaks, and leave the others (2026-12-28, subtask 2.9)
- **Fixed:** a PAN in small letters with gaps, `kavita49 @ybl`, dots between groups, and an Aadhaar with a digit missing or added.
- **Left:** cases where a fix would hide too much ordinary text, such as an account number with no clue. They are listed in `docs/TESTING.md`.

## 42. Any LLM that accepts OpenAI's message format (2026-12-28, subtask 3.1)
- **Why:** our own address, `/v1/chat/completions`, uses the same format, so messages need no translation. The address, key and model are settings, so changing the provider needs no code.
- **Rejected:** Claude with Anthropic's own library. We would have to translate between two formats. Also rejected as the only choice: a local model. It still works, because Ollama accepts the same format.
- **Not chosen yet:** the actual provider. We need one for 3.6, the first real call.

## 43. Plain web requests with httpx2, no LLM library (2026-12-28, subtask 3.1)
- **Why:** we need one request to one address, and every step stays visible.
- **Cost:** no automatic retries. If the LLM fails, the app gets an error and can try again itself.

## 44. LLM errors never repeat the LLM's words (2026-12-28, subtask 3.1)
- **Why:** some providers quote your message in their error replies. Copying that could put message text into our logs.
- **Cost:** when something fails, we see only a status number, such as 401 for a wrong key.

## 45. The LLM's address must use https (2026-12-28, subtask 3.1)
- **Why:** with `http`, anyone on the way could read the messages and our key. A model on the same computer may use `http`, because nothing leaves the machine.

## 46. Our settings choose the model, not the app (2026-12-28, subtask 3.2)
- **Why:** the key and the bill belong to whoever runs the proxy, so an app shouldn't be able to pick an expensive model.
- An app may still send a model name, because OpenAI's library always does. The answer says which model was really used.

## 47. Mask every message, not only the user's (2026-12-28, subtask 3.2)
- **Why:** apps often put customer details into the system message, and older replies contain restored values.

## 48. One shared key, sent as `Authorization: Bearer` (2026-12-28, subtask 3.3)
- **Why:** OpenAI's library already sends its key this way, so an app only has to put our key into its `api_key` setting.
- **Cost:** every app shares the same key, so we can't tell apps apart. If the key leaks, all of them need a new one.

## 49. Only `/health` and the API docs pages work without a key (2026-12-28, subtask 3.3)
- `/health` says only "ok". The pages at `/docs` describe the addresses, which are public on GitHub anyway.
- A test tries every address of the app without a key, so a new one can't be left open by mistake.

## 50. Refuse fields we don't know (2026-12-28, subtask 3.4)
- **Why:** a field such as `user` could hold PII, and a field such as `stream` asks for something we don't do. Before, both were dropped without a word.
- **Cost:** apps that send common options, such as `temperature` or `max_tokens`, get status 422 until we support them.
- **Accepted:** `model`, because OpenAI's library always sends it, and `stream: false`.

## 51. At most 100,000 bytes per request (2026-12-28, subtask 3.4)
- **Why:** the most awkward request of that size took 2.13 seconds to check, and an ordinary one 0.08. Longer ones would let one app keep the server busy.
- **Cost:** a very long chat is refused with status 413. A Hindi letter takes 3 bytes, so Hindi reaches the limit after about 33,000 letters.

## 52. A value found once is hidden in the whole request (2026-12-28, subtask 3.4)
- **Why:** "mera account 12345678901 hai" was masked, but the next message, "12345678901 galat hai", went to the LLM as it was.
- **Cost:** if we take an order number for an account number once, it is hidden everywhere in that request.

## 53. The log shows the kind of an unexpected error, not its text (2026-12-28, subtask 3.5)
- **Why:** an error's text can quote a message, as in `ValueError: cannot handle ABCPK1234F`.
- **Cost:** finding a bug is a bit harder. The log still shows the last 10 steps in the code.

## 54. Our own request log instead of Uvicorn's (2026-12-28, subtask 3.5)
- **Why:** Uvicorn logs the full web address, and someone may put PII there. Ours shows only addresses we know, and the status.
- **Cost:** the log no longer shows the caller's IP address.

## 55. When the LLM fails, answer 502 with the reason (2026-12-28, subtask 3.5)
- **Why:** the app can tell "the LLM is busy" from "DPDP Shield is broken" (500). Our reasons never contain the LLM's words (decision 44).

## 56. Groq with `openai/gpt-oss-120b` for the first real calls (2026-12-28, subtask 3.6)
- **Why:** the owner has a Groq key, and Groq accepts OpenAI's message format. This is the larger of its two current production models, and its "thinking" comes in a separate field, not inside the reply.
- **Rejected:** Groq's Llama models. Its deprecations page gives them a shutdown date in August 2026.
- **Good to know:** Groq's docs say it doesn't keep inputs by default, but may log them for up to 30 days to investigate errors or abuse. "Zero Data Retention" in its Data Controls settings is offered to all customers. Its servers for stored data are in the United States.
- This is only a setting in `.env`. Another provider needs no code change.

## 57. Postgres 18, not 19 (2026-12-28, subtask 4.1)
- **Why:** Postgres 19 came out only a month ago. Version 18 has had seven rounds of fixes, and is supported until November 2030.

## 58. A separate database for tests (2026-12-28, subtask 4.1)
- **Why:** tests delete everything between two checks. With their own database, they can never delete real data.
- It lives in memory, so it is fast and always starts empty.
- **Rejected:** a pretend database. It would accept SQL that the real Postgres refuses.

## 59. The database is only reachable from this computer (2026-12-28, subtask 4.1)
- **Why:** Docker opens a port to the whole network unless we write `127.0.0.1` in front of it.

## 60. psycopg with a connection pool (2026-12-28, subtask 4.2)
- psycopg is the library that connects Python to Postgres.
- **Why:** it lets us write plain SQL (decision 3), and its pool shares a few open connections between all requests.
- We use its ready-made "binary" version, because it needs no extra tools to install.

## 61. The app creates its own tables (2026-12-28, subtask 4.2)
- **Why:** one step less to forget. Every line of `schema.sql` can be repeated safely.
- **Cost:** this can only add tables. Changing an existing table later needs a separate step.

## 62. No database, no start (2026-12-28, subtask 4.2)
- **Why:** without the database we can't check consent, so the app could only refuse everything.
- If the database goes away later, the app answers 503 and recovers by itself.

## 63. User and purpose travel in headers (2026-12-28, subtask 4.3)
- **Why:** web servers log addresses, so a user ID doesn't belong in one. And OpenAI's library can add headers to a chat request, but its fixed form has no place for our own fields.

## 64. Refuse a user ID that is personal data (2026-12-28, subtask 4.3)
- **Why:** we save the ID. If an app used the phone number as the ID, we would be storing PII.
- **How:** letters, digits, `-` and `_` only, and no ID that is mostly a phone number, PAN or Aadhaar.
- **Cost:** IDs made only of 10 or 12 digits are a problem, because they can't be told apart from a phone number or an Aadhaar. In a test, 45% of random 10-digit IDs and 9% of random 12-digit IDs were refused. Such an app needs a letter-rich or random ID.
- **Rejected:** refusing every ID in which our detector finds something. That refused up to 7% of short random IDs.

## 65. Keep withdrawn consent (2026-12-28, subtask 4.3)
- **Why:** the project should be able to answer "who allowed this, and when?", also after the user changed their mind.
- Erasing a user completely comes in Phase 5.

## 66. Save the record before calling the LLM (2026-12-28, subtask 4.5)
- **Why:** if saving fails, nothing is sent. So there can't be a call without a record.
- If the app crashes during a call, the row stays "started". That means: it was probably sent, and we don't know how it ended.
- If only the end can't be noted, the user still gets the reply. The call is already on record.

## 67. Count PII, don't describe it (2026-12-28, subtask 4.5)
- **Why:** `{"PAN": 1}` shows what kind of data was involved, and tells nobody whose PAN it was. We don't save the length of the message, or a fingerprint of it, either.
- It counts different values, so the same PAN written twice counts once.

## 68. Erase everything now, although a one-year rule is coming (2026-12-28, subtask 5.1)
- **What the law says:** we read both texts on the ministry's own website.
  - [The Act](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf), section 12(3): erase on request, unless a law requires keeping the data.
  - [The Rules, G.S.R. 846(E)](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), rule 8(3): keep personal data and logs of the processing for at least one year, for the purposes in the Seventh Schedule, which are uses by the State. The rule's own example says "even if X deletes her account".
  - Rule 6(1)(e) also asks for one year of logs, to investigate unauthorised access.
- **When:** rule 1(4) starts rules 5 to 16 eighteen months after publication in November 2025, so around the middle of May 2027. We found no notified change of that date, but we can't rule one out.
- **We chose:** `DELETE /users` removes all rows of the user at once, as planned.
- **Why:** the rule isn't in force yet, and this project holds no real data.
- **Cost:** once the rule applies, erasing at once may break it. Whoever uses this for real people must ask a lawyer first, and will probably need a one-year hold. We haven't built that.
- **Rejected:** keeping the call log without the user ID. It would no longer show whose data it was, so it probably wouldn't meet the rule either.

## 69. Check consent a second time, just before the call (2026-12-28, subtask 5.2)
- **Why:** a user could be erased, or withdraw, while we were masking their message. A test showed that the LLM was still called. Now the second check and saving the call are one step, and an erasure waits until that step is done.
- **Cost:** one more short database query for each chat request.
- **Rejected:** checking only once, after masking. Then we would work on the message of a user who never agreed.

## 70. Erasing an unknown user is not an error (2026-12-28, subtask 5.2)
- **Why:** if our answer gets lost, the app can safely ask again. It gets zeros instead of an error.

## 71. A receipt doesn't say whose it is (2026-12-28, subtask 5.3)
- **Why:** a list of erased users would mean that they aren't gone. We save a random number, the time, and how many rows were deleted.
- **Cost:** only the app can link a receipt to a user. If it loses the receipt, we can't help.
- **Rejected:** saving a fingerprint (hash) of the user ID. Anyone who has the ID could make the same fingerprint, and so find the user again.

## 72. The rules of the exam, written before running it (2026-12-28, subtask 6.1)
- **The detector** is the one in commit `d942615`. After the exam, we don't change the detector or the scoring for this release, whatever the result.
- **The target:** 97% recall on Aadhaar, PAN and UPI. It counts as reached only if all three reach it in both groups: Hinglish and Hindi, and English.
- **We publish** every table and every mistake.
- **Why now:** choosing the rules after seeing the score would let us pick the ones that look best.

## 73. Publish the weak account score, and don't fix it now (2026-12-28, subtask 6.2)
- **Why:** if we changed the detector to pass these messages, the exam would measure only how well we copied its answers.
- **Cost:** this version leaks about 1 in 5 bank account numbers of the exam. The README says so at the top of its limits.
- **Later:** a new version may use these messages for practice, but then someone has to write a new exam, best of all a person and not the AI.

## 74. The image contains only what it needs (2026-12-28, subtask 6.3)
- **How:** `.dockerignore` keeps everything out except the code and the list of libraries. The app runs as a normal user, not as root.
- **Why:** an image is easy to share, so a key inside it would leak. `.env` is read when the container starts and is never copied into the image.
- **Rejected:** the usual list of files to leave out. If someone adds a new secret file, it is easy to forget to add it to such a list.

## 75. Docker for users, uv for developers (2026-12-28, subtask 6.3)
- **Why:** with Docker, one command starts everything. While writing code, `uv run uvicorn ... --reload` is quicker, because it restarts after every change.
- Both use port 8000, so only one can run at a time.

## 76. Pin what GitHub runs (2026-12-28, subtask 6.4)
- **Why:** the workflow runs programs written by others. We name one exact version of each action, and the fingerprint of uv, so nobody can swap them later.
- **Cost:** we must update these numbers by hand.
- **Rejected:** switching the fingerprint check off when it stopped our first run. The check did its job: it didn't know this uv version yet.

## 77. Vercel and Neon for the public demo (2026-12-28, planning)
- **Why:** both are free. Vercel runs FastAPI and doesn't need a minute to wake up, as Render's free server does. Neon's free database has no expiry date that we found, while Render's is deleted after 30 days.
- **Cost:** Vercel's free plan is for personal, non-commercial use only. Vercel may run several copies of the app at once, so counters must live in the database and not in memory.

## 78. Check who the database is, not only encrypt (2026-12-28, subtask 7.1)
- **Why:** over the internet, encryption alone doesn't help if the other side is an impostor. `verify-full` also checks the server's certificate and its name.
- **How:** we tested it against Neon's public address with made-up login details. With the database library's own certificate path, even the real server was refused. With the computer's path, the real server was accepted, and a wrong server name was refused.

## 79. The demo is an app of its own (2026-12-28, subtask 7.2)
- **Why:** the proxy's addresses are not on the public website at all, so nobody can try to guess its key there. The demo calls the proxy's functions directly, so it still runs the same consent check, masking, log and erasure.
- **Rejected:** letting the page call the proxy. The browser would then need the API key, and every visitor could read it.

## 80. Show first, then send (2026-12-28, planning)
- **Why:** visitors will type real data, whatever we write above the box, and our detector misses some of it. So they see exactly what the LLM would get, before anything is sent or saved.
- **Rejected:** letting them pick ready-made messages only. Then nobody could really try it.

## 81. Count the demo's use in the database, without names (2026-12-28, subtask 7.3)
- **Why:** Groq's free plan allows 100 requests a day. When 90 are used, the demo says so instead of failing.
- **The visitor limit is only a courtesy:** someone who deletes the cookie, or sends many messages at the same moment, gets more than five. The daily total is strict.
- **Rejected:** limiting by internet address. That would mean saving personal data about every visitor.
- **Cost:** one person can use up the whole day for everyone. The preview still works then.

## 82. Delete the demo's rows after one day (2026-12-28, subtask 7.3)
- **How:** whenever the demo starts or someone sends a message. If nobody comes, old rows wait until the next visit. The page says so.
- Only rows with the purpose `demo_chat` are deleted, so running the demo on your own computer never touches other rows.

## 83. A plain page, with strict rules for the browser (2026-12-28, subtask 7.4)
- **How:** three files with plain HTML, CSS and JavaScript. A header (Content Security Policy) tells the browser to run only our own script file. Typed text is always shown as text, never as HTML.
- **Why:** if someone types code into the box, it can't run, even if we make a mistake in one of the two places.
- **Rejected:** React or another library. The page has a few buttons, and every library is more code to trust and to learn.
- **Cost:** no fonts, pictures or visitor counters from other websites. For a page about privacy, that is a good thing.

## 84. Upload only a short list of files to Vercel (2026-12-29, subtask 7.5)
- **How:** `.vercelignore` keeps everything out except the app, its settings files and the list of libraries. A dry run, which uploads nothing, showed exactly 20 files.
- **Why:** we deploy from our own computer, so private notes in the project folder could be uploaded too. A list of what is allowed can't forget a new secret file.
- **Rejected for now:** letting Vercel read the project from GitHub. It would start with `main`, which doesn't have the demo yet.

## 85. Server and database in Singapore (2026-12-29, subtask 7.5)
- **Why:** Neon has no region in India, and Singapore is the nearest. The server asks the database several times for each message, so they should be close to each other. Vercel's default is Washington.
- **How:** `vercel.json` sets the region. It also says that this is a FastAPI app, because Vercel didn't recognise it: the dry run said "Other".
- We use Neon's direct address, not the one with `-pooler`. The app gives each connection a time limit of 5 seconds when it starts, and Neon's pooler doesn't keep that setting for one user only.

## 86. Say exactly which script the AI should use (2026-12-29, subtask 7.6)
- **Why:** "the language and script of the user" was too vague. The model answered Hinglish in Hindi script, which many people who type Hinglish don't expect.
- **How:** the instruction now names the case, gives an example in English letters, and allows Devanagari only if the user writes it.
- **Cost:** the instruction is a little longer, and an LLM can still ignore it.

## 87. Host our own font (2026-12-29, subtask 8.1)
- **Which:** Anek, by the Indian foundry Ek Type. It has Latin and Hindi letters that belong together, and its licence allows us to include it.
- **How:** two files in `demo/files/`. The Hindi one is large (258 KB), so the browser loads it only if there is Hindi text on the page.
- **Rejected:** loading it from Google. Every visitor's internet address would go to one more company, on a page about privacy.
- This replaces the part of decision 83 that said the page has no fonts or pictures. They still never come from other websites.

## 88. Colours with a meaning (2026-12-29, subtask 8.1)
- **How:** violet, like a stamp pad, always means "hidden". Red always means "leaked".
- **Why:** the results show 375 dots, one for each value of the exam. The 13 red ones say more than "96.5%", and nobody can overlook them.

## 89. Quote the official text, not articles about it (2026-12-29, subtask 8.1)
- **Why:** we read the Act, the Rules, two government press releases and the Reserve Bank's guidance on the official websites. Articles disagreed about dates.
- **What we don't say:** that DPDP Shield makes anyone compliant. The page says what the law asks, what we do, and the one-year log rule that we haven't built.
- **Cost:** the law can change. Someone must check the dates again, at the latest before 13 May 2027.

## 90. MIT licence (2026-12-29)
- **Why:** without a licence, people could read the code but had no clear permission to use it. MIT is short, common and easy to understand.
- **Cost:** anyone may use the code in a closed product too. They only have to keep the copyright notice.
- The font Anek keeps its own licence, the SIL Open Font License.

## 91. One ink, one highlighter (2026-12-29, subtask 9.1)
- **How:** white, black and indigo. Yellow is only a marker pen for what matters, and red is only for leaks.
- **Why:** when few things have a colour, the colour says something. The orange areas of Phase 8 said nothing.

## 92. The scene at the top is scripted, and says so (2026-12-29, subtask 9.1)
- **How:** five made-up messages play in an endless loop in the visitor's browser. Nothing is sent to our server or to Groq.
- **Why:** real answers would use up the daily limit of 90 without anybody asking for them.
- **Honest:** the page says "scripted answers". A test sends all five messages to the real shield and checks that it hides the same details.
- **Pause:** movement that never stops can disturb people, so there is a button. If the visitor's device asks for less motion, the scene waits for "Play".

## 93. The GitHub card waits (2026-12-29, subtask 9.1)
- **Why:** a pop-up at the start hides the page from people who don't know it yet. This one comes after the results, stays away from the tool, and doesn't return during the visit once it is closed.
- **Cost:** fewer people see it. It remembers nothing after a reload, because we didn't want to store more about visitors.
