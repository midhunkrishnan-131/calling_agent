# Diya AI 2.0 — Stage 6B: Data Architecture & Repository Mapping

## 1. Local SQLite vs Proposed Supabase Mapping

| Local SQLite Table (`diya_local.db`) | Local Repository | Proposed Production Target | Status Label |
| --- | --- | --- | --- |
| `knowledge_documents` | `SQLiteKnowledgeRepository` | Existing Diya knowledge table (if any) or additive `diya_knowledge_documents` + Supabase Storage | **Blocked pending access** / **Requires explicit approval** |
| `knowledge_chunks` | `SQLiteKnowledgeRepository` | Additive `diya_knowledge_chunks` with `pgvector` column + GIN `tsvector` | **Proposed** / **Requires explicit approval** |
| `faqs` | `SQLiteKnowledgeRepository` | Existing FAQ table (if present) or additive `diya_faqs` | **Blocked pending access** |
| `prompt_versions` | `SQLitePromptRepository` | Additive `diya_prompt_versions` | **Proposed** / **Requires explicit approval** |
| `conversation_messages` | `SQLiteSessionRepository` | Additive `diya_conversation_messages` (keyed by `session_id` / `interaction_id`) | **Proposed** / **Requires explicit approval** |
| `evaluation_datasets`, `evaluation_runs`, `unanswered_questions` | `SQLiteEvaluationRepository` | Additive evaluation tables for offline/staging quality tracking | **Proposed** / **Requires explicit approval** |
| `admin_accounts`, `admin_sessions` | `SQLiteAuthRepository` | Replaced by **Supabase Auth** (`auth.users`) + existing Reach Us OS role/profile mapping | **Blocked pending access** |
| `audit_logs` | `SQLiteAuthRepository` | Additive `diya_audit_logs` or existing Reach Us OS audit table | **Blocked pending access** |

## 2. Knowledge & RAG Separation (Local vs Production)

- **Local (`v0.5.0-local-rc1`):** SQLite tables + `HashingEmbeddingProvider` (`local-hashing-v2`, 256-dim) + Python-side hybrid scoring (`0.6 * keyword + 0.4 * semantic`). **Verified.**
- **Production (Proposed):**
  - Raw files stored in a dedicated Supabase Storage bucket (preserving existing buckets).
  - Neural `EmbeddingProvider` generates embeddings on ingestion/update.
  - Hybrid search executed via parameterized PostgreSQL query or approved RPC combining `tsvector` + `pgvector` cosine distance. **Proposed** / **Requires explicit approval**.
- **Shared Tables (Chris & Ancy):** Read-only or untouched; zero schema changes or destructive migrations permitted. **Verified.**
