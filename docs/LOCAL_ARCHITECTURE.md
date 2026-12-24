# Diya AI 2.0 — Local Architecture

## System Overview

Diya AI 2.0 is a modular FastAPI + SQLite + HTML/CSS/JS local AI platform:

- **API Layer (`app/api/routes/`):** `health.py`, `auth.py`, `diya.py`, `knowledge.py`, `evaluation.py`, `sarvam.py`.
- **Auth & RBAC (`app/auth/`):** Argon2id password hashing, SHA-256 hashed session tokens in SQLite, `HttpOnly` + `SameSite=Lax` cookies, double-submit CSRF validation, sliding-window login rate limiter, and `owner`/`admin`/`viewer` RBAC.
- **AI Engine (`app/ai/`):** `ConversationEngine`, `MockAIProvider`, `ResponseHandler`, `PromptManager` (versioned in SQLite), and `ContextManager` (persisted in SQLite `conversation_messages`).
- **Knowledge & RAG (`app/knowledge/`):** PDF/DOCX/TXT extraction, boundary-aware chunking, weighted unigram/bigram/trigram hashing embeddings (`local-hashing-v2`), and hybrid retrieval (`0.6 * keyword + 0.4 * semantic`, `retrieval_min_score=0.40`).
- **Evaluation (`app/evaluation/`):** 7-category test dataset, heuristic metrics separated from human review, regression run comparison, and unanswered-question-to-FAQ workflow.
- **Sarvam Adapter (`app/integrations/sarvam/`):** Verified `on_start`, `run`, `on_end`, and Transcript API contracts, exponential backoff retries, HMAC-SHA256 webhook validation, deduplication, and `MockSarvamProvider`.
- **Persistence (`app/repositories/`):** `SQLiteDatabase` (`backend/data/diya_local.db`, WAL/foreign keys enabled) behind repository interfaces so Supabase can be plugged in later.
- **Admin Dashboard (`frontend/`):** 7-section responsive SPA (`Overview`, `Knowledge Base`, `FAQ Manager`, `Prompt Manager`, `Conversation Testing`, `Quality & Evaluation`, `Accounts & Audit`).
