# Diya AI 2.0 — Round 2 Migration Plan

## Guiding Principles

1. **Zero Data Loss & Zero Downtime:** Existing Supabase tables, records, SQL functions, RLS policies, and Edge Functions remain untouched during migration.
2. **Additive Only:** New Diya 2.0 tables (`pgvector` chunks, evaluation runs, unanswered questions) are proposed as additive schemas and only created after explicit review and approval.
3. **Approval Gate:** Every cutover step requires staging verification and explicit sign-off.

## Phased Migration Strategy

### Phase A: Schema Inspection & Additive Preparation
1. Inspect existing Supabase schema and Edge Functions in read-only mode.
2. Map existing FAQ/knowledge tables (if any) to `KnowledgeRepository`.
3. Submit additive SQL DDL for `pgvector` and evaluation tables for approval.

### Phase B: Local JSON → Supabase Data Backfill
1. Export any validated local development data (`knowledge_store.json`, `prompts.json`, `evaluation_store.json`) via an idempotent Python backfill script.
2. Re-compute embeddings using the Round 2 neural `EmbeddingProvider`.
3. Verify record counts, SHA-256 `content_hash` integrity, and `is_published` flags.

### Phase C: Shadow Mode (Dual-Run Verification)
1. Point a **staging** Sarvam agent copy to the new FastAPI webhook endpoints (`/api/v1/integrations/sarvam/webhooks/*`).
2. Compare RAG grounding, latency, and `on_end` transcript ingestion against existing production Edge Functions without altering live Vobiz routing.

### Phase D: Controlled Cutover
1. Switch production Sarvam webhook URLs to the new FastAPI service during a low-traffic window.
2. Keep existing Edge Functions intact as a warm fallback for immediate rollback.
