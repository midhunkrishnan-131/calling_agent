# Diya AI 2.0 — Stage 7C: Known Issues

1. **Live Sarvam Chat Inference Not Executed:** No live `SARVAM_API_KEY` is configured in this local environment; `SarvamChatProvider` was verified against mocked `/v2/chat/completions` HTTP responses and SSE streams.
2. **In-Memory Observability Metrics:** `LLMObservabilityTracker` resets on server restart (sufficient for local/staging diagnostics; persist to metrics store in production).
3. **Rule-Based Injection Sanitizer:** `sanitize_retrieved_evidence` catches common directive patterns; defense-in-depth still relies on `<retrieved_evidence>` delimiter instructions.
