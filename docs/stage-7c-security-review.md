# Diya AI 2.0 — Stage 7C: Security Review

- **Credential Isolation:** `SARVAM_API_KEY` is read server-side only; `SarvamAuthProvider` masks keys in `repr()`, and `GET /api/v1/diya/llm-metrics` never exposes keys, PII, or conversation text.
- **Prompt Injection Defense:** `sanitize_retrieved_evidence` neutralizes common directive-injection phrases inside retrieved documents before prompt assembly.
- **Fail-Closed Auth & Errors:** Missing/invalid keys raise `AIProviderAuthError` (`502`), rate limits return `429`, and timeouts return `504` without stack traces.
