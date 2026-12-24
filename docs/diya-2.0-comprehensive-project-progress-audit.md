# Diya AI 2.0: Comprehensive Project Progress Audit

**Audit date:** 2026-12-23
**Scope change (same day):** the team confirmed n8n is not needed. It is removed from the scoring and plan, which moves development from 41% to 43%. Other findings describe the code as audited; the Error Logs page added afterwards is not scored.
**Branch:** `dev/stage-6c-supabase-prep`
**Scope:** repository code, tests, configuration and documentation. No implementation file was changed. No production system was contacted.

## How this was verified

| Method | What was done |
|---|---|
| Code review | Read the backend, voice, AI, RAG, auth, database, deployment and Sarvam modules, and the main frontend API layer. The larger `app.js` was spot-checked, not read line by line. |
| Test run | Ran the full suite on a throwaway copy, offline: **111 passed in 46 s** (Python 3.14.7). The local database was unchanged. |
| Defect probes | Reproduced suspected defects in-process against the copy. Results marked **(reproduced)**. |
| Public docs | Checked Sarvam's published webhook and chat documentation. |
| Not verified | Docker build and runtime (no Docker on the audit shell's PATH), soak tests (no soak script in the repository), any live Sarvam, Vobiz or Supabase behaviour, Python 3.12 test run. |

---

## 1. Executive Summary

Diya 2.0 is a **well-structured local prototype**. The admin backend, authentication, knowledge base and dashboard work locally. The parts that make it a calling agent mostly do not exist yet.

- **Development completion: about 43%**
- **Production readiness: about 13%**
- **It cannot take or place a real call today.** There is no Vobiz code, no live AI call has ever been made, and nothing connects to Supabase.

Five findings the stage reports do not mention:

1. **The Sarvam webhooks do not match Sarvam's published contract.** A post-call delivery signed the documented way is rejected (401), and the documented payload fails validation (422). (reproduced)
2. **Retrieval fails for Malayalam and Manglish questions against English knowledge**, and also for a simple English paraphrase. Neural embeddings do not fix Malayalam. (reproduced)
3. **The call path ignores dashboard prompt edits** and stores call transcripts only in memory. (reproduced)
4. **A barge-in during playback erases the call transcript.** (reproduced)
5. **Almost all work since the first release is uncommitted, and the repository has no remote.** One commit, 22 modified files, 155 untracked files, inside a OneDrive folder.

Passing tests did not catch these because the tests were written against the same assumptions as the code and use mock providers.

## 2. Overall Project Completion Percentage: **43%**

**Method.** Each area of the project vision has a weight (share of total effort, a judgement call). Each has a score for how much of the real requirement works. Mocks and simulations earn little, because the real integration still has to be built. Treat the total as ±7 points.

| Area | Weight | Score | Points |
|---|---:|---:|---:|
| Backend core, API, errors, config | 6 | 80% | 4.80 |
| Authentication and RBAC | 6 | 75% | 4.50 |
| Knowledge base, ingestion, FAQ | 8 | 80% | 6.40 |
| RAG retrieval and grounding | 9 | 50% | 4.50 |
| Prompt management and versioning | 4 | 60% | 2.40 |
| Conversation context and memory | 5 | 35% | 1.75 |
| Sarvam LLM | 6 | 55% | 3.30 |
| STT, TTS, real-time audio | 8 | 5% | 0.40 |
| Voice lifecycle and Sarvam webhooks | 7 | 35% | 2.45 |
| Vobiz telephony and outbound calling | 9 | 0% | 0.00 |
| Supabase integration | 8 | 3% | 0.24 |
| Response evaluation | 3 | 60% | 1.80 |
| Admin dashboard | 5 | 70% | 3.50 |
| Call outcomes, reporting, analytics | 4 | 20% | 0.80 |
| Monitoring and logging | 4 | 60% | 2.40 |
| Deployment and CI | 4 | 55% | 2.20 |
| **Total** | **96** | | **41.44 (43%)** |

## 3. Production Readiness Percentage: **13%**

Readiness is scored on evidence that something works for real customers, not on code existing.

| Gate | Weight | Score | Points |
|---|---:|---:|---:|
| Live telephony call path | 20 | 0% | 0.00 |
| Sarvam integration validated live | 15 | 5% | 0.75 |
| Production data layer and parity | 15 | 0% | 0.00 |
| Security | 12 | 35% | 4.20 |
| AI quality in target languages | 10 | 15% | 1.50 |
| Reliability and scale | 8 | 30% | 2.40 |
| Deployment and operations | 8 | 25% | 2.00 |
| Observability and alerting | 6 | 25% | 1.50 |
| Backup and restore | 3 | 30% | 0.90 |
| Privacy and compliance | 3 | 0% | 0.00 |
| **Total** | **100** | | **13.25** |

The percentage is secondary to the gates: the first three are essentially at zero, so **the answer to "can we run customer calls" is no**.

## 4. Completed Stages

"Complete" means complete for its local scope only.

| Stage | Verdict | Notes |
|---|---|---|
| 1 SQLite persistence | COMPLETE | Older JSON-file stores still exist beside SQLite and one of them is used by the Sarvam webhook (section 7). |
| 2 Authentication and RBAC | COMPLETE (local) | No password change, account disable or delete routes. |
| 3 Initial RAG | COMPLETE with quality defects | Section 9. |
| 4 Browser E2E | COMPLETE | Ran and passed in this audit. |
| 5 Local release candidate | COMPLETE | The only committed state. |
| 7F.1 Browser E2E | COMPLETE | Against simulated voice. |
| 7G Integration reliability | COMPLETE against mocks | |
| 7I.1 Soak tests | REPORTED, not reproducible | Script is not in the repository. The ~18 req/s is a measured test load with a mock AI, not a capacity figure. |
| 7J Deployment config | COMPLETE as files | CI has never run: the workflow is untracked and there is no remote. |

## 5. Incomplete Stages

| Stage | Verdict | Reason |
|---|---|---|
| 6A Supabase discovery | BLOCKED | The five documents record that access was unavailable. **They contain no schema, RLS, function or dependency inventory.** |
| 6B Integration architecture | PARTIAL | Proposals only, resting on unknown schemas. |
| 6C-0 / 6C-1 | 6C-0 done, 6C-1 BLOCKED | Environment safeguards exist; zero database objects inspected. |
| 7A Neural embeddings | PARTIAL | Implemented but **off**: default, Compose and Docker all use hashing. The model is not baked into the image and downloads are disabled, so `neural` mode would fail in the container. |
| 7B Advanced RAG | PARTIAL | Reranker is disabled by default and has never executed with a real model. |
| 7C Sarvam LLM | MOCK ONLY | Never called live. |
| 7D LLM quality validation | MOCK ONLY | Language quality of a real model is untested. |
| 7E Offline improvements | PARTIAL | Malayalam tokenizer works within Malayalam text; it does not cross languages. |
| 7F Voice simulation | MOCK ONLY | Text in, text out; no audio anywhere. |
| 7H Observability | PARTIAL | In-process counters; alerts are never delivered to anyone. |
| 7I Reliability | PARTIAL | Backup is a function with no scheduler, CLI or off-host copy. |
| 7J.1 CPU-only PyTorch | NEEDS VERIFICATION | See section 13. |

## 6. Feature-by-Feature Assessment

| Feature | Status |
|---|---|
| FastAPI backend, error handling | COMPLETE |
| Local login, sessions, CSRF, three roles | COMPLETE |
| Account lifecycle (password change, disable, delete) | NOT IMPLEMENTED |
| Supabase Auth / JWT roles | NOT IMPLEMENTED |
| Document ingestion (PDF, DOCX, TXT) | COMPLETE (no OCR, no background processing) |
| FAQ management | COMPLETE |
| Keyword retrieval | COMPLETE |
| Semantic retrieval (neural) | PARTIALLY COMPLETE (off by default) |
| Cross-encoder reranking | NEEDS VERIFICATION |
| Cross-lingual retrieval (Malayalam, Manglish) | NOT IMPLEMENTED |
| Grounding and safe fallback | PARTIALLY COMPLETE |
| Prompt editing and version storage | PARTIALLY COMPLETE (no history or rollback route) |
| Conversation memory | PARTIALLY COMPLETE (10 messages; older ones deleted) |
| Long-term customer memory | NOT IMPLEMENTED |
| Sarvam chat provider | NEEDS VERIFICATION |
| LLM streaming | PARTIALLY COMPLETE (written, never used by the engine) |
| STT / TTS | MOCK ONLY |
| Voice session lifecycle, silence, interruption | MOCK ONLY |
| Sarvam webhooks | PARTIALLY COMPLETE (does not match published contract) |
| Sarvam transcript API client | PARTIALLY COMPLETE (no route calls it) |
| Vobiz integration | NOT IMPLEMENTED (no code at all) |
| Outbound calling, queue, campaigns, retries | NOT IMPLEMENTED |
| Voice-agent management (create, configure, publish agents) | NOT IMPLEMENTED |
| Call outcomes | MOCK ONLY (real webhook outcomes are not persisted) |
| Call reporting and analytics | NOT IMPLEMENTED |
| Response evaluation | PARTIALLY COMPLETE (always uses the mock model) |
| Admin dashboard | PARTIALLY COMPLETE |
| Structured logging and redaction | COMPLETE |
| Metrics and alerts | PARTIALLY COMPLETE |
| SQLite backup and restore | PARTIALLY COMPLETE |
| Docker image and Compose | NEEDS VERIFICATION |
| CI/CD | NEEDS VERIFICATION (never run); no CD |
| Supabase data layer | BLOCKED |
| Reuse of existing Edge Functions | BLOCKED |

## 7. Backend Audit

**Strengths.** Clear layering (routes, services, repositories), typed schemas, consistent error envelopes, request and trace IDs, fail-closed check for the Supabase backend setting.

**Defects.**

| Severity | Finding | Location |
|---|---|---|
| High | Sarvam webhook service builds its own `PromptManager` from a JSON file while the dashboard saves to SQLite. Prompt edits never reach calls. (reproduced) | [adapter.py:97](../backend/app/integrations/sarvam/adapter.py#L97) |
| High | The same service uses an in-memory `ContextManager`. `on_end` transcripts are lost on restart and invisible to the dashboard. (reproduced) | [adapter.py:105](../backend/app/integrations/sarvam/adapter.py#L105) |
| High | Transcript turns are paired by position, assuming the caller speaks first. With an agent greeting, roles are swapped and the last turn is dropped. (reproduced) | [adapter.py:192](../backend/app/integrations/sarvam/adapter.py#L192) |
| High | Interrupt during playback: the interrupt saves a stale copy of the session and the whole transcript disappears. (reproduced) | [session_manager.py:208](../backend/app/voice/session_manager.py#L208) |
| Medium | Creating a simulation with an existing ID silently resets it. (reproduced) | [repository.py:83](../backend/app/voice/repository.py#L83) |
| Medium | A retried `on_start` returns empty variables, so a retry after a lost response leaves the call without context. (reproduced) | [adapter.py:115](../backend/app/integrations/sarvam/adapter.py#L115) |
| Medium | Unmatched URLs become new metric keys: 200 random 404s created 200 entries. Unbounded memory growth from any unauthenticated client. (reproduced) | [main.py:73](../backend/app/main.py#L73) |
| Medium | Uploads are read fully into memory before the size limit is applied. | [knowledge.py:66](../backend/app/api/routes/knowledge.py#L66) |
| Medium | SQLite, embedding and ingestion work runs synchronously inside async routes and blocks the event loop. | services, repositories |
| Low | `/ready` checks for embedding modes `neural`/`fallback`; the real modes are `neural`/`auto`. `neural_model_loaded` is hard-coded false. | [health.py:47](../backend/app/api/routes/health.py#L47) |
| Low | `DiyaService` test-message path and `SarvamAIProviderStub` are leftovers that duplicate the chat engine. | `services/diya_service.py`, `ai/provider_interface.py` |

## 8. Frontend Audit

- Static HTML, CSS and JavaScript served by FastAPI at `/dashboard`. About 2,900 lines; `app.js` is a single 1,461-line file, which will cause merge conflicts with several developers.
- Table data is mostly written with `textContent`. Two places use `innerHTML` with server values: [app.js:1185](../frontend/js/app.js#L1185) (speaker, language) and [app.js:1323](../frontend/js/app.js#L1323) (alert severity). Both values are server-controlled enums today, so risk is low, but they should use `textContent`.
- Monitoring page polls every 10 seconds.
- Missing: real call list and detail, live call view, outcomes and reports, agent configuration, campaign management, account management beyond create and list, prompt history and rollback.

## 9. AI and RAG Audit

**Pipeline:** rule-based query processing, hybrid retrieval (0.6 keyword + 0.4 semantic), threshold 0.40, context builder, lexical grounding check, provider.

**Measured with two English FAQs (reproduced):**

| Query | Hashing (default) | Neural MiniLM |
|---|---|---|
| Exact English question | pass 0.90 | pass 0.92 |
| "When can I call for help?" | fail 0.03 | fail 0.17 |
| Malayalam support-hours question | no result | fail 0.04 |
| "support time eppozha?" (Manglish) | fail 0.27 | fail 0.35 |
| "refund kittumo?" (Manglish) | fail 0.34 | pass 0.43 |

This is a small probe, not a benchmark, but the causes are structural:

1. **A purely semantic match can never pass.** With no keyword overlap the score is at most 0.4 × similarity, and the threshold is 0.40 ([retriever.py:209](../backend/app/knowledge/retriever.py#L209)).
2. **The hashing embedder ignores Malayalam script** (tokenises `[a-z0-9]` only), and `all-MiniLM-L6-v2` is an English model. A multilingual embedding model is needed.
3. **Retrieval loads every chunk and recomputes IDF per query:** 5 ms at 100 chunks, 56 ms at 1,000, 167 ms at 3,000 (hashing, this laptop). It grows linearly.

**Other gaps.**

- Evaluation always uses `MockAIProvider` ([evaluation_service.py:60](../backend/app/services/evaluation_service.py#L60)), so the quality dashboard cannot evaluate Sarvam. The default dataset has 7 fictional cases and no Malayalam or Manglish.
- The LLM provider has no retry or circuit breaker and opens a new HTTP client per request, adding connection setup to each turn.
- **Endpoint needs a live check.** The default path is `/v2/chat/completions` ([config.py:22](../backend/app/core/config.py#L22)). Sarvam's [chat completion reference](https://docs.sarvam.ai/api-reference/chat/chat-completions-v1) lists `/v1/chat/completions` for `sarvam-105b-conversations`; another [Sarvam model page](https://docs.sarvam.ai/api/getting-started/models/sarvam-105b) indicates `/v2` also serves it. It is configurable through `LLM_CHAT_PATH`.
- Injection filtering is a short English regex list; it is easy to bypass and should not be the only defence.

## 10. Voice Agent Audit

### 10.1 The architecture question to settle first

The Stage 6B design has **Sarvam's managed voice agent (Samvaad) run the call**, with Diya only answering webhooks. Under that design:

- the Python voice engine, silence detector and interruption manager are **not in the call path**;
- the `SarvamChatProvider` is probably not in the call path either, because Sarvam's agent generates the speech.

The alternative is a self-orchestrated pipeline (Vobiz audio stream, STT, Diya RAG and LLM, TTS), which is far more work and has higher latency risk. **The team should confirm which one the existing production Diya uses before building more voice code.**

### 10.2 Contract mismatches with Sarvam's published documentation

| Item | Code | Published docs |
|---|---|---|
| Signature header | `x-sarvam-signature` | `Sarvam-Signature` plus `Sarvam-Timestamp` |
| Signed content | body | `<timestamp>.<body>` |
| Replay protection | none | reject timestamps older than 5 minutes |
| Outcome field | `status` (required) | campaign: `completion_status`, `connectivity_status`; inbound: none |
| Transcript text | `content`, roles `user`/`assistant` | `en_text` (inbound adds `indic_text`), roles `user`/`agent` |

Sources: [campaign webhook payload](https://docs.sarvam.ai/voice-agents/api/campaigns/webhooks/webhook-payload), [inbound webhook payload](https://docs.sarvam.ai/voice-agents/api/deployments/webhooks/webhook-payload), [changelog](https://docs.sarvam.ai/changelog) (signing added 2026-11-16).

**Needs verification:** the `on_start` request and response shape is [not specified](https://docs.sarvam.ai/voice-agents/build/on-start-on-end-hooks) on the public page. Sarvam's [API tool page](https://docs.sarvam.ai/voice-agents/build/tools/https-tool) lists bearer, API key and basic authentication and does not mention signing. If tool calls are not signed, Diya's tool-query endpoint will reject every call once a webhook secret is set. The capability matrix marks these items "Verified"; no live verification has happened.

The existing production setup may use inline webhook URLs, which Sarvam does not sign. Check the live account.

### 10.3 Latency risks

No end-to-end voice latency has been measured. Full LLM responses are awaited before speaking, retrieval grows with corpus size, and hosting region, TLS and cold model load are undecided.

## 11. Database and Supabase Audit

- **Local:** SQLite with 14 tables, parameterised queries, foreign keys, verified backup function. No schema versioning or migration tool. WAL mode is not enabled.
- **Data loss by design:** conversation history beyond 10 messages is deleted on every turn ([sqlite_repositories.py:348](../backend/app/repositories/sqlite_repositories.py#L348)). The context window and the record of what was said must be separated.
- **Supabase:** no client, repository or auth code. Settings fields and a startup guard only. Note that setting `STORAGE_BACKEND=supabase` passes validation in staging or production but **the services still use SQLite**.
- **Unknown:** all table names, RLS policies, functions, triggers, Edge Function contracts, and what Chris and Ancy share. Nothing should be designed as final until these are read.

## 12. Security Audit

**Good:** Argon2id, hashed session tokens, double-submit CSRF, role checks on routes, log redaction, non-root container, no real secrets found by a pattern scan of the working tree (matches were test fixtures and placeholders; Git history is a single commit and was not separately scanned).

| Severity | Gap |
|---|---|
| Critical | With an empty webhook secret, signature checking is skipped entirely and anyone can call the webhooks, including reading knowledge through tool-query. (reproduced) [webhook_handler.py:18](../backend/app/integrations/sarvam/webhook_handler.py#L18) |
| Critical | `APP_ENV=production` accepts mock AI, SQLite, no webhook secret and insecure cookies. (reproduced) [config.py:101](../backend/app/core/config.py#L101) |
| High | No replay protection on webhooks; duplicate detection is in memory only. |
| High | No rate limiting on anything except failed logins. Login limiting is per process and keyed on client IP, which behind a proxy is one IP for everyone. |
| Medium | No TLS or reverse proxy implementation (design document only), no security headers, `/docs` exposed in every environment. |
| Medium | Caller numbers and transcripts have no retention, masking, consent or deletion policy, and SQLite is unencrypted. |
| Medium | A local database and any future `.env` sit in a OneDrive-synced folder. |
| Low | No dependency, secret or image scanning; dependencies are version ranges with no lock file. |

No penetration test or full security review has been done.

## 13. DevOps and Docker Audit

- **Dockerfile:** multi-stage, non-root, health check. Defaults to development and mock mode.
- **CPU-only PyTorch:** the Dockerfile change is present. [stage-7j-cpu-final-verification.md](stage-7j-cpu-final-verification.md) reports a successful no-cache build (4 m 39 s, 10.2 GB to 2.43 GB, 111 tests in the container). **I could not reproduce it**, so treat it as reported.
- **Two corrections to the summary:** the constraint lives in the Dockerfile, not `requirements.txt`; and `torch` is **not pinned** to 2.16.0, so a later build can pull a different version.
- **Stale documents:** `stage-7j-final-readiness-report.md` and `stage-7j-container-test-report.md` still say the Docker tests were blocked.
- **CI:** compile, `pip check`, non-browser tests, Compose check, image build. Never executed. Browser tests are excluded. No lint, type check or scan.
- **Version drift:** local Python 3.14.7, CI and Docker 3.12.
- **Missing:** remote repository, image registry, deployment target, CD, TLS, secret manager, staging environment, rollback procedure that has been rehearsed.

## 14. Performance and Reliability Audit

| Claim | Assessment |
|---|---|
| 0 failures over 5 and 15 minutes | Reported. Mock AI and hashing embeddings, so it measures local plumbing only. |
| p95 ≈ 49 ms | Will not hold with a real LLM, which adds a network round trip and generation time. |
| Concurrency to 30 | In-process, mock. Says nothing about concurrent calls. |

**Limits:** single process only (rate limiter, metrics, error buffer, webhook deduplication, playback tasks are in memory); single-file SQLite writes; no job queue; no circuit breaker; no load test with real providers.

## 15. Critical Blockers

| # | Blocker | Needed from | Unblocks |
|---|---|---|---|
| 1 | Reach Us OS repository (`supabase/functions`, migrations) | Repository owner | Everything about parity |
| 2 | Read-only Supabase schema and RLS export, plus an isolated dev project | Supabase admin | Data layer, auth |
| 3 | Sarvam development key and workspace access | Account owner | LLM, webhooks, agent config |
| 4 | Vobiz documentation, sandbox or test number, current routing setup | Account owner | All telephony |
| 5 | Decision: Samvaad-managed or self-orchestrated voice | Team lead | Voice design |
| 6 | Uncommitted work and no remote | Team, today | Four people cannot work without it |

Ask for items 1 to 4 now: they set the schedule more than coding does.

## 16. Four-Developer Work Allocation

**Rule:** each shared file has one owner; others change it by pull request reviewed by that owner.

### Developer 1: Voice and telephony
- **Owns:** `integrations/`, `voice/`, `api/routes/sarvam.py`, `api/routes/voice.py`, `schemas/voice.py`
- **Build:** align signature, payload and transcript handling with the published contract; persist transcripts and outcomes; fix barge-in and role pairing; then Vobiz and outbound calling.
- **Depends on:** Sarvam and Vobiz access; Developer 2 for call tables.
- **Deliverables:** contract document from real captured payloads, staging webhooks, first test call.
- **Tests:** recorded-payload contract tests, signature and replay tests, concurrency tests for interruption.

### Developer 2: Data and platform
- **Owns:** `repositories/`, `services/auth_service.py`, `auth/`, `core/config.py`, `core/exceptions.py`, `ai/context_manager.py`, `requirements.txt`
- **Build:** separate history from context window; one prompt and session store; production config checks; account lifecycle; schema discovery; Supabase repositories and auth.
- **Depends on:** Supabase and Reach Us OS access.
- **Deliverables:** schema and dependency inventory, repository interfaces, Supabase adapters without unapproved migrations.
- **Tests:** shared contract tests run against SQLite and isolated Supabase; RLS tests per role.

### Developer 3: AI and RAG
- **Owns:** `knowledge/`, `ai/engine.py`, `ai/sarvam_chat_provider.py`, `ai/prompt_manager.py`, `evaluation/`, `services/conversation_service.py`, `services/knowledge_service.py`, `services/evaluation_service.py`
- **Build:** Malayalam and Manglish evaluation set first; multilingual embeddings; re-weight and re-threshold retrieval; live Sarvam evaluation; retries and streaming; vector search when the database allows.
- **Depends on:** Sarvam key; native speakers to label data.
- **Deliverables:** labelled set of at least 150 queries, before-and-after report.
- **Tests:** recall@3, false-grounding rate, latency percentiles, injection cases.

### Developer 4: DevOps, security and dashboard
- **Owns:** `Dockerfile`, Compose, `.github/`, `monitoring/`, `main.py`, `core/logging.py`, `frontend/`
- **Build:** remote and branch protection, green CI, pinned dependencies, TLS and proxy, secret management, rate limiting, alert delivery, scheduled backups; split `app.js`; call list and reports screens.
- **Depends on:** hosting decision; Developers 1 and 2 for call APIs.
- **Deliverables:** staging environment, runbook, rehearsed rollback.
- **Tests:** browser tests in CI, restore drill, load test, security scans.

### Integration
Agree the call record shape and repository interfaces in week 1. Merge to one integration branch at least twice a week with CI green.

## 17. Remaining Development Roadmap

Estimates assume four full-time developers. They are rough, and integration phases start counting **when the access in section 15 arrives**.

### Local development (can start now)

| Stage | Time | Acceptance criteria |
|---|---|---|
| 7K Stabilise | 3–5 days | All work committed and pushed; CI green; Docker build reproduced by a second person; section 7 High items and both Critical security items fixed with tests. |
| 7L Contract realignment | 1 week | Documented Sarvam payloads and signatures accepted; transcripts and outcomes persisted. |
| 7M Multilingual RAG | 2–3 weeks | On the labelled set: recall@3 ≥ 85% per language and false grounding ≤ 2% (proposed targets). |

### Integration development (needs access)

| Stage | Time | Dependencies | Acceptance criteria |
|---|---|---|---|
| 8A Discovery | 1–2 weeks | Blockers 1–3 | Inventory of tables, RLS, functions, workflows and shared use, reviewed by owners. |
| 8B Supabase adapters | 2–4 weeks | 8A | Contract tests pass on isolated project; no unapproved schema change. |
| 8C Sarvam live | 1–2 weeks | Blocker 4 | Real LLM and webhooks verified; captured payloads stored as fixtures. |
| 8D Vobiz and calling | 2–5 weeks | Blockers 5, 6 | Test calls in and out with correct outcomes. |

### Staging

| Stage | Time | Acceptance criteria |
|---|---|---|
| 9 Staging and parity | 3–4 weeks | Every existing Diya behaviour mapped and passing side by side; load test at twice expected peak calls; restore and rollback drills done; security review closed; agreed response-latency target met. |

### Controlled production rollout

| Stage | Time | Acceptance criteria |
|---|---|---|
| 10 Internal pilot | 1–2 weeks | Calls to team numbers only, explicitly approved. |
| 11 Gradual traffic | 3–4 weeks | 5%, 25%, 50%, 100%, each step approved; rollback on error rate above 1% or latency breach; old system kept until parity is signed off. |

**Overall:** roughly **4 to 6 months** to full rollout if access arrives within the first two weeks. Without access, only the local stages can proceed.

## 18. Production Deployment Checklist

See [diya-2.0-production-readiness-checklist.md](diya-2.0-production-readiness-checklist.md).

## 19. Final Technical Recommendation

1. **Today:** commit, create a private remote and push. Consider moving the working copy out of OneDrive.
2. **This week:** request the five access items and decide the voice architecture.
3. **Stop adding simulation features.** Further mock work raises the test count, not readiness.
4. **Fix the reproduced defects** and make production configuration fail closed.
5. **Capture one real Sarvam payload early.** It is the cheapest way to remove the largest unknown.
6. **Keep the current production Diya system untouched** until Stage 9 parity is demonstrated.

---

## Direct answer

**How much is completed?** About **43% of development** and **13% of production readiness**. The local admin and knowledge platform is largely built; the calling agent is not.

**Biggest remaining challenge?** Connecting to the real world: Vobiz, Sarvam's actual contract, and the existing Supabase system with its shared dependencies, none of which can currently be seen or tested. The biggest challenge inside our own code is retrieval in Malayalam and Manglish.

**What should the four developers build next?** Developer 1: match the Sarvam contract and persist calls. Developer 2: fix the data model and start schema discovery. Developer 3: build the multilingual evaluation set and fix retrieval. Developer 4: remote, CI, fail-closed configuration and staging.
