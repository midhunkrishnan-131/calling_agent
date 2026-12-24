# Diya AI 2.0 — Stage 7C: Performance & Observability Report

- `LLMObservabilityTracker` (`app/ai/llm_observability.py`) records `provider`, `model`, `request_count`, `error_count`, `timeout_count`, `fallback_count`, `avg_latency_ms`, and `token_usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`).
- **Mock vs Real Inference Distinction:** All Stage 7C automated tests used `httpx.MockTransport` (`MockSarvam` HTTP responses). Live Sarvam Chat API latency and real model inference quality remain **NOT TESTED** until a valid `SARVAM_API_KEY` is supplied in staging.
