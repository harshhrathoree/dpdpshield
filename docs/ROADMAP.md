# Roadmap

Each subtask is explained, built, tested, documented and committed before the next one starts.

## Phase 0: Setup
- [x] 0.1 Git repo, ignore rules, Docker check
- [x] 0.2 Python project with locked library versions
- [x] 0.3 Settings, health check, first tests
- [x] 0.4 Main docs
- [ ] 0.5 Publish to GitHub

## Phase 1: Test messages, before any detector
Writing the exam before the answers keeps the final score honest.
- [ ] 1.1 Aadhaar checksum (Verhoeff)
- [ ] 1.2 Fill message templates with fake values
- [ ] 1.3 60 development messages, used for tuning
- [ ] 1.4 300 test messages, then frozen

## Phase 2: Detect and mask
- [ ] 2.1 PAN and IFSC
- [ ] 2.2 Aadhaar
- [ ] 2.3 Phone
- [ ] 2.4 UPI ID
- [ ] 2.5 Bank account
- [ ] 2.6 Overlapping matches
- [ ] 2.7 Mask values with labels
- [ ] 2.8 Restore values in replies
- [ ] 2.9 Measure on the development messages and fix misses

## Phase 3: The proxy
- [ ] 3.1 LLM client
- [ ] 3.2 `POST /v1/chat/completions`
- [ ] 3.3 API key check
- [ ] 3.4 Refuse anything we can't mask safely
- [ ] 3.5 Clear errors, with no PII in server logs
- [ ] 3.6 One real LLM call

## Phase 4: Postgres, consent and purpose log
- [ ] 4.1 Postgres with Docker Compose
- [ ] 4.2 Tables, connection pool, `GET /ready`
- [ ] 4.3 Give and withdraw consent
- [ ] 4.4 Block calls without consent
- [ ] 4.5 Log every call and its purpose
- [ ] 4.6 Prove no PII is stored

## Phase 5: One-call erasure
- [ ] 5.1 Check the log retention rule in the official Gazette
- [ ] 5.2 `DELETE /users`
- [ ] 5.3 Erasure receipt
- [ ] 5.4 Prove the user is gone

## Phase 6: Final score and release
- [ ] 6.1 Run the frozen 300-message test once
- [ ] 6.2 Study the misses
- [ ] 6.3 Dockerfile and full Compose setup
- [ ] 6.4 Tests run on every push
- [ ] 6.5 Final README

**Target:** 97% recall on Aadhaar, PAN and UPI. This is a goal, not a result. We publish whatever we measure.
