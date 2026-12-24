# Diya AI 2.0 — Supabase Integration Readiness

**Status:** **READY FOR CONTROLLED SUPABASE INTEGRATION** (pending explicit user approval).

## What Is Ready Behind Clean Interfaces

- **`KnowledgeRepository` (`app/repositories/knowledge_store.py`)**: Swap `SQLiteKnowledgeRepository` for `SupabaseKnowledgeRepository` (`pgvector` + Storage) without changing `KnowledgeService` or `KnowledgeRetriever`.
- **`EvaluationRepository` (`app/services/evaluation_service.py`)**: Swap `SQLiteEvaluationRepository` for `SupabaseEvaluationRepository` without changing `EvaluationRunner`.
- **Auth & Sessions (`app/auth/rbac.py`, `app/services/auth_service.py`)**: Swap local Argon2id/SQLite session verification for Supabase JWT verification while preserving `require_roles(...)`.
- **`EmbeddingProvider` (`app/knowledge/embeddings.py`)**: Swap `HashingEmbeddingProvider` for a neural embedding model.

## Pre-Conditions Before Starting Supabase Integration

1. Read-only inspection of the existing production Supabase schema, SQL functions, RLS policies, and Edge Functions.
2. Explicit approval for any additive `pgvector` or evaluation tables (no destructive migrations).
3. Staging Supabase project credentials configured in server-side secret management.
