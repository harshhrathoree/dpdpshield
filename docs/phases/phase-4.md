# Phase 4: Postgres, consent and the purpose log

**Goal:** the LLM is only called when the user has agreed to that purpose, and every call is on record, without its content.

**Status:** in progress. This page becomes a full guide when the phase ends.

- [x] 4.1 Postgres with Docker Compose
- [x] 4.2 Tables, connection pool, `GET /ready`
- [x] 4.3 Give and withdraw consent
- [x] 4.4 Block calls without consent
- [ ] 4.5 Log every call and its purpose
- [ ] 4.6 Prove no PII is stored
