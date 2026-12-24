# Diya AI 2.0 — Stage 6B: Phased Migration Roadmap

```mermaid
flowchart LR
    P1["1. Local RC (v0.5.0-local-rc1)"] --> P2["2. Isolated Dev Supabase"]
    P2 --> P3["3. Shadow Testing (Staging Sarvam)"]
    P3 --> P4["4. Staging Validation & Parity"]
    P4 --> P5["5. Controlled Prod Rollout"]
    P5 -.->|"Error > 1% or Latency Breach"| RB["Instant Rollback to Edge Functions"]
```

## Phase Gates (No Switching Off Existing Infra Before Parity)

1. **Phase 1 — Local Development (`Verified`):** Complete (`v0.5.0-local-rc1`, 54/54 tests passing).
2. **Phase 2 — Isolated Development Supabase (`Proposed` / `Requires explicit approval`):**
   - Complete Stage 6A read-only discovery on existing Reach Us OS schema first.
   - Provision an isolated dev Supabase project; test `SupabaseKnowledgeRepository`, `SupabaseEvaluationRepository`, and Supabase Auth JWT verification.
3. **Phase 3 — Shadow Testing (`Proposed`):**
   - Point a **staging** Sarvam agent copy at FastAPI (`/api/v1/integrations/sarvam/webhooks/*`).
   - Compare RAG grounding, latency, and transcript ingestion against existing Edge Functions; live Vobiz routing untouched.
4. **Phase 4 — Staging Validation (`Proposed`):**
   - Run EvaluationRunner regression suite + Playwright E2E against staging Supabase + staging Sarvam.
   - Verify 100% parity on call outcomes, unanswered tracking, and RBAC.
5. **Phase 5 — Controlled Production Rollout (`Requires explicit approval`):**
   - Repoint production Sarvam webhook URLs during low-traffic window; keep existing Edge Functions warm.
6. **Phase 6 — Rollback (`Proposed`):**
   - Instant webhook URL revert to existing Supabase Edge Functions + previous container image tag; PITR database snapshot before any additive migration.
