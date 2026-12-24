# Diya AI 2.0 — Local Release Notes (v0.5.0-local-rc1)

## Release Highlights

- **Stage 1 — SQLite Persistence:** Local transactional SQLite storage (`backend/data/diya_local.db`) for knowledge documents, chunks, FAQs, prompt versions, conversation sessions, evaluation runs, unanswered questions, accounts, sessions, and audit logs.
- **Stage 2 — Local Auth & RBAC:** Argon2id password hashing, SHA-256 hashed sessions, `HttpOnly` cookies, CSRF protection, brute-force lockout, `owner`/`admin`/`viewer` RBAC, audit logging, and safe CLI Owner bootstrap (`python -m app.auth.bootstrap`).
- **Stage 3 — AI, RAG & Sarvam Adapter:** Boundary-aware chunking, weighted `local-hashing-v2` embeddings, hybrid search (`retrieval_min_score=0.40`), Sarvam exponential backoff retries, and 12 failure-case tests.
- **Stage 4 — Dashboard Auth & Playwright E2E:** Owner-only `Accounts & Audit` page, role-aware UI, automatic `401` re-auth, and headless Chromium E2E verification across desktop, laptop, tablet, and mobile viewports.
- **Stage 5 — Local Release Candidate Verification:** Clean `.gitignore`, `.env.example`, hardware-documented benchmarks, and 54/54 passing tests.
