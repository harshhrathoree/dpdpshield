# Roadmap

Each subtask is explained, built, tested, documented and committed before the next one starts.

## Phase 0: Setup
- [x] 0.1 Git repo, ignore rules, Docker check
- [x] 0.2 Python project with locked library versions
- [x] 0.3 Settings, health check, first tests
- [x] 0.4 Main docs
- [x] 0.5 Publish to GitHub

## Phase 1: Test messages, before any detector
Writing the exam before the answers keeps the final score honest.
- [x] 1.1 Aadhaar checksum (Verhoeff)
- [x] 1.2 Fill message templates with fake values
- [x] 1.3 Development messages, used for tuning: 60 Hinglish and Hindi, 15 English
- [x] 1.4 Test messages, then frozen: 300 Hinglish and Hindi, 60 English

## Phase 2: Detect and mask
- [x] 2.1 PAN and IFSC
- [x] 2.2 Aadhaar
- [x] 2.3 Phone
- [x] 2.4 UPI ID
- [x] 2.5 Bank account
- [x] 2.6 Overlapping matches
- [x] 2.7 Mask values with labels
- [x] 2.8 Restore values in replies
- [x] 2.9 Measure on the development messages and fix misses

## Phase 3: The proxy
- [x] 3.1 LLM client
- [x] 3.2 `POST /v1/chat/completions`
- [x] 3.3 API key check
- [x] 3.4 Refuse anything we can't mask safely
- [x] 3.5 Clear errors, with no PII in server logs
- [x] 3.6 One real LLM call

## Phase 4: Postgres, consent and purpose log
- [x] 4.1 Postgres with Docker Compose
- [x] 4.2 Tables, connection pool, `GET /ready`
- [x] 4.3 Give and withdraw consent
- [x] 4.4 Block calls without consent
- [x] 4.5 Log every call and its purpose
- [x] 4.6 Prove no PII is stored

## Phase 5: One-call erasure
- [x] 5.1 Check the log retention rule in the official Gazette
- [x] 5.2 `DELETE /users`
- [x] 5.3 Erasure receipt
- [x] 5.4 Prove the user is gone

## Phase 6: Final score and release
- [x] 6.1 Run the frozen test once, and score each language separately
- [x] 6.2 Study the misses
- [x] 6.3 Dockerfile and full Compose setup
- [x] 6.4 Tests run on every push
- [x] 6.5 Final README

**Target:** 97% recall on Aadhaar, PAN and UPI. **Result:** reached on our exam, with at least 98.0% for each, in both language groups. Bank accounts had no target and are weak: 13 of 63 leaked. See `docs/TESTING.md`, 6.1.

## Phase 7: A public demo
- [x] 7.1 Settings for a hosted database, and a limit on reply length
- [x] 7.2 The demo's server part: preview, send, stored rows, erase
- [x] 7.3 Limits, and cleanup after one day
- [x] 7.4 The page, for phone and computer
- [x] 7.5 Put it online
- [x] 7.6 Test the live link, and write the guide

## Phase 8: A page that explains itself
- [x] 8.1 The page: drawings, problem and solution, results, and the law
- [x] 8.2 GitHub: links, description, and a README with a picture
- [x] 8.3 Put it online

## Phase 9: A calmer page that moves
- [x] 9.1 Fewer colours, an endless scene at the top, a marker for what matters, and a card with the GitHub account
- [x] 9.2 Put it online
