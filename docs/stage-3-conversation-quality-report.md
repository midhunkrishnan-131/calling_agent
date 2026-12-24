# Diya AI 2.0 — Stage 3 Conversation Quality Report

## Verified Behaviours

- **Session & Context Persistence:** `ContextManager` persists turns in SQLite (`conversation_messages`) across backend restarts and enforces `max_history_messages`.
- **Concurrent Session Isolation:** `test_concurrent_sessions_isolation` ran 10 concurrent sessions via `asyncio.gather` and verified 0 cross-session leaks.
- **Response Grounding & Unknown-Answer Handling:** Grounded queries include `sources` attribution; missing-knowledge queries trigger controlled fallbacks (`grounded: false`) and record `UnansweredQuestion` entries.
- **Prompt Consistency:** `PromptManager` persists versioned prompt configs in SQLite `prompt_versions` and rejects blank prompt fields (`422 VALIDATION_ERROR`).
