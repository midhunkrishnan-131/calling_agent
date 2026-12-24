# Diya AI 2.0 — Stage 6B: Target Integration Architecture

**Stage:** Architecture Design Only (No code or production changes)  
**Baseline:** Local Release Candidate `v0.5.0-local-rc1`

## 1. Target System Topology

```mermaid
flowchart LR
    Customer["Customer (PSTN)"] --> Vobiz["Vobiz Telephony (Existing)"]
    Vobiz --> Sarvam["Sarvam AI Voice Agent (Samvaad)"]
    Sarvam -->|"on_start / run / on_end (HMAC-SHA256)"| FastAPI["Diya 2.0 FastAPI Backend"]
    Admin["Owner / Admin / Viewer"] -->|"HTTPS + JWT / Cookie"| Dashboard["Admin Dashboard / Reach Us OS"]
    Dashboard -->|"REST + CSRF / JWT"| FastAPI
    FastAPI --> PromptMgr["PromptManager & ContextManager"]
    FastAPI --> RAG["KnowledgeRetriever (Hybrid RAG)"]
    FastAPI --> Eval["EvaluationRunner & Quality Monitor"]
    FastAPI -->|"Repository Interfaces"| DB["Supabase PostgreSQL + pgvector (Proposed)"]
    FastAPI -->|"Existing Contracts Intact"| Shared["Shared Reach Us OS / Chris / Ancy"]
```

## 2. Architectural Decisions & Status Labels

| Decision | Label | Details |
| --- | --- | --- |
| FastAPI modular services & repository interfaces (`v0.5.0-local-rc1`) | **Verified** | Tested locally (`54 passed` in `pytest`). |
| Sarvam AI remains voice AI provider (`on_start`, `run`, `on_end`, Transcript API) | **Verified** | Confirmed against `docs.sarvam.ai` in Task 9. |
| Vobiz remains telephony provider; live call routing untouched | **Verified** | Telephony carrier boundary remains outside FastAPI. |
| Python backend connects to Supabase via repository adapters | **Proposed** | Swap `SQLite*Repository` for `Supabase*Repository` without altering service logic. |
| Knowledge Base uses neural `EmbeddingProvider` + `pgvector` in production | **Proposed** | Replaces local `HashingEmbeddingProvider` (`local-hashing-v2`). |
| Existing Reach Us OS Edge Functions, Chris, and Ancy modules stay untouched | **Verified** | No shared Edge Functions or tables will be modified. |
| Exact Supabase table & RPC mappings | **Blocked pending access** | Live schema and `supabase/functions/` unavailable in Stage 6A. |
| Creation of any new Supabase tables (`pgvector`, eval runs) | **Requires explicit approval** | Must be reviewed after Stage 6A schema discovery completes. |
