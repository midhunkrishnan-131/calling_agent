# Diya AI 2.0: Production Readiness Checklist

**As of:** 2026-12-23. **Current verdict: NOT READY for customer calls.**
Details: [progress audit](diya-2.0-comprehensive-project-progress-audit.md).

Tick a box only with evidence (test output, report or approval). Code existing is not evidence.
Owners D1–D4 match the audit's work allocation (voice, data, AI, DevOps).

## 0. Foundations
- [ ] All work committed and pushed to a private remote (D4)
- [ ] CI has run and is green (D4)
- [ ] Docker build and container checks reproduced independently (D4)
- [ ] Dependencies, including `torch`, pinned (D2)
- [ ] Voice architecture decided: Samvaad-managed or self-orchestrated (lead)

## 1. Access and approvals
- [ ] Reach Us OS repository, read-only
- [ ] Supabase schema and RLS export, and an isolated dev project
- [ ] Sarvam development key and workspace IDs
- [ ] Vobiz documentation, test number, current routing
- [ ] Written approval gate for schema changes, webhook cutover and first production call

## 2. Sarvam
- [ ] Chat endpoint path and model confirmed with a live call (D3)
- [ ] Signature verification matches `Sarvam-Signature` and `Sarvam-Timestamp` (D1)
- [ ] Replay window enforced (D1)
- [ ] `on_start`, tool-query and post-call payloads verified against captured requests (D1)
- [ ] Tool-query authentication method confirmed (D1)
- [ ] Retries, timeouts, rate-limit handling and fallback tested live (D3)

## 3. Telephony and call lifecycle
- [ ] Vobiz integration built and tested inbound and outbound (D1)
- [ ] Webhooks validated; unsigned requests rejected (D1)
- [ ] All outcomes persisted: connected, busy, no answer, failed, partial (D1)
- [ ] Duplicate and out-of-order events handled durably (D1)
- [ ] STT and TTS verified in English, Malayalam and Manglish (D1)
- [ ] Interruption and silence behaviour verified on real calls (D1)
- [ ] Concurrent calls tested at twice expected peak (D4)
- [ ] Response latency target agreed and met (D1, D3)
- [ ] Human handoff or safe ending when AI or provider fails (D1)

## 4. AI quality
- [ ] Labelled English, Malayalam and Manglish set (D3)
- [ ] Retrieval recall and false-grounding targets met (D3)
- [ ] Evaluation runs against the real model (D3)
- [ ] Native-speaker review of responses (D3)
- [ ] Prompt injection tests passed (D3)
- [ ] Dashboard prompt changes reach live calls; rollback works (D1, D3)

## 5. Data and Supabase
- [ ] Schema, RLS, functions and shared dependencies (Chris, Ancy) inventoried (D2)
- [ ] Supabase repositories pass contract tests (D2)
- [ ] No unapproved migration; no production Edge Function modified (D2)
- [ ] Supabase Auth role mapping verified (D2)
- [ ] Full transcripts retained separately from the LLM context window (D2)
- [ ] Conversation memory requirements met (D2, D3)

## 6. Parity with the existing system
- [ ] Every existing behaviour mapped to a Diya 2.0 or retained component (D1, D2)
- [ ] Side-by-side comparison passed (all)
- [ ] Existing system left running until parity is signed off (lead)

## 7. Security and privacy
- [ ] Production startup fails on mock AI, missing webhook secret or insecure cookies (D2)
- [ ] Secrets in a secret manager; none in Git, images, frontend or logs (D4)
- [ ] TLS, security headers, API docs disabled (D4)
- [ ] Distributed rate limiting (D4)
- [ ] Upload size enforced before reading; metric keys bounded (D4)
- [ ] Account password change and disable (D2)
- [ ] Recording and transcript consent, retention, masking and deletion (lead)
- [ ] Security review and penetration test findings closed (D4)

## 8. Reliability and operations
- [ ] Shared state externalised, or single-instance limit accepted in writing (D2, D4)
- [ ] Scheduled off-host backups and a successful restore drill (D4)
- [ ] Alerts delivered to a person, with an on-call owner (D4)
- [ ] Provider failure and recovery tested (D1, D3)
- [ ] Load and soak tests with real providers in staging; scripts in the repository (D4)
- [ ] Runbook and incident process (D4)

## 9. Rollout and rollback
- [ ] Staging mirrors production (D4)
- [ ] Rollback rehearsed: webhook URL revert and previous image (D4, D1)
- [ ] Old Diya system kept running and verified able to take traffic back (lead)
- [ ] Internal pilot approved and passed
- [ ] Each traffic step (5%, 25%, 50%, 100%) approved separately
