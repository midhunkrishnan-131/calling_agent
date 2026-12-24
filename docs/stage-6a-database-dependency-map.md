# Diya AI 2.0 — Stage 6A: Database Dependency Map

**Discovery Status:** **BLOCKED — Authorized Read-Only Supabase Access Unavailable**

## Purpose

Once read-only schema access is granted, this document will map:
- Tables owned exclusively by Diya vs shared Reach Us OS tables (e.g., users, organizations, call logs, campaigns).
- Foreign key dependencies (`information_schema.table_constraints`) and triggers/views referencing Diya tables.
- Storage buckets shared with other Reach Us OS modules.

## Local Release Candidate Interfaces Ready for Mapping

- `KnowledgeRepository` (`backend/app/repositories/knowledge_store.py`)
- `EvaluationRepository` (`backend/app/services/evaluation_service.py`)
- `SQLiteAuthRepository` / `get_current_user` (`backend/app/auth/rbac.py`)
