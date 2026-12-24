# Stage 7H: LLM Monitoring Report

## 1. Mock vs Real Provider Separation (`LLMObservabilityTracker`)
- `snapshot()` separates `mock_provider_metrics` (`provider == "mock"`) from `real_provider_metrics` (`sarvam_chat` or other real providers), with `is_mock` clearly flagged.
- Tracks `request_count`, `success_count`, `error_count`, `timeout_count`, `rate_limit_count`, `auth_error_count`, `fallback_count`, `avg_latency_ms`, `p95_latency_ms`, `avg_ttft_ms`, and `token_usage`.
- Verified in `test_7h_llm_mock_vs_real_classification_and_rag_voice_system_metrics`.
- **Honesty note:** No live `SARVAM_API_KEY` is configured (`live_inference_verified: false`); `real_provider_metrics` remains unused in live mode.
