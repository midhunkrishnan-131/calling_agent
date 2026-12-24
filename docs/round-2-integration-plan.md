# Diya AI 2.0 — Round 2 Integration Plan

> [!IMPORTANT]
> No production Supabase tables, Edge Functions, Sarvam settings, or Vobiz routes may be modified without explicit inspection of the live production repository and written approval.

## 1. Supabase Integration (Non-Destructive)

1. **Pre-Integration Inspection:** Export/inspect existing Supabase schema, SQL functions, RLS policies, and RPC contracts in a read-only pass.
2. **Repository Adapters:** Implement `SupabaseKnowledgeRepository` (behind `KnowledgeRepository`) and `SupabaseEvaluationRepository` using the existing `repositories/` interfaces.
3. **Preservation Guarantees:**
   - Do **not** alter, drop, or rename existing tables, columns, constraints, SQL functions, or RLS policies.
   - Any new tables (e.g., `diya_knowledge_documents`, `diya_knowledge_chunks` with `pgvector`, `diya_evaluation_runs`, `diya_unanswered_questions`) require explicit schema review and approval before creation.
   - Existing Edge Functions remain active until shadow-testing passes.

## 2. Knowledge Infrastructure

- **Persistent Storage:** Replace `LocalKnowledgeRepository` JSON with Supabase Storage (raw files) + PostgreSQL metadata + `pgvector` chunk embeddings.
- **Embedding Generation:** Implement a neural `EmbeddingProvider` (e.g., OpenAI/Sarvam/local sentence-transformer) behind `app/knowledge/embeddings.py`.
- **Hybrid Search:** Combine PostgreSQL full-text search (`tsvector` / GIN) with `pgvector` cosine similarity (`<=>`) in `KnowledgeRetriever`, preserving `category`, `tags`, `is_published`, and `version`.

## 3. Sarvam AI Integration

- **Adapter Wiring:** Configure `SarvamHttpClient` and `SarvamWebhookHandler` with staging `SARVAM_API_KEY` and `SARVAM_WEBHOOK_SECRET`.
- **Verified Hook Mapping:**
  - `on_start` → `SarvamConversationAdapter.build_on_start_variables` (injects `PromptManager` variables into `agent_variables`).
  - `run` tool → `SarvamConversationAdapter.execute_tool_query` (hybrid RAG lookup returning grounded `answer_context` or controlled fallback).
  - `on_end` → `SarvamConversationAdapter.ingest_on_end_transcript` (records `status`, `duration`, `interaction_transcript`, deduplicated).
  - Analytics API → `SarvamHttpClient.get_interaction_transcript` for post-call verification.

## 4. Vobiz Telephony Boundary

- **Managed by Vobiz:** SIP trunking, inbound/outbound PSTN routing, caller ID, carrier CDRs.
- **Managed by Sarvam AI:** Voice stream handling, STT/TTS, turn-taking, and firing lifecycle webhooks to Diya Python Backend.
- **Rule:** Diya Python Backend does **not** directly control Vobiz SIP routing in Round 2; live call routing stays untouched.

## 5. Monitoring & Observability

- **Health:** `/health` (liveness) and `/health/ready` (readiness checking Supabase & Sarvam config).
- **Metrics & Tracking:** Structured JSON logs for API latency (p50/p95), error rates, call outcomes (`connected`, `no_answer`, `busy`, `failed`, `completed`), retrieval hit/fallback rates, and unanswered questions.
- **Alerting & Audit Logs:** Alert on 5xx spikes, webhook signature failures, and Sarvam timeout increases; log all admin mutations (doc upload/delete/publish, FAQ edits, prompt updates) with actor user ID and timestamp.
