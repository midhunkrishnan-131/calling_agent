# Stage 7D: Performance Report

## 1. Scope & Honesty Statement

- **Mock Streaming & Latency Measurement:** `test_stage7d_streaming_ttft_mock_measurement` in `backend/tests/test_stage7d_llm_qa.py` verified that `SarvamChatProvider.generate_stream` yields streaming chunks and records positive `ttft_ms` and `total_ms` over `httpx.MockTransport`.
- **Real Inference Latency, TTFT, Token Usage, Error/Timeout Rates, and Live Memory Footprint:** **BLOCKED / NOT TESTED** because `SARVAM_API_KEY` is not configured. Mock transport timings reflect in-process fixture execution rather than real Sarvam network/inference latency, so mock timings are not reported as production performance benchmarks.

## 2. Verified Performance & Failure Instrumentation

| Metric / Mechanism | Implementation | Verification Status |
| --- | --- | --- |
| Streaming TTFT & total latency | `SarvamChatProvider.generate_stream` + `test_stage7d_streaming_ttft_mock_measurement` | **PASS (Mock SSE)** |
| Usage & latency tracking | `LLMObservabilityTracker` (`backend/app/ai/llm_observability.py`) | **PASS (Mock)** |
| Timeout & rate-limit handling | `Settings.llm_timeout_seconds` + `test_sarvam_chat_error_handling_timeout_auth_ratelimit_invalid_unavail` | **PASS (Mock)** |
| Full local pytest suite runtime | `74 passed in 17.81s` (`.\.venv\Scripts\python.exe -m pytest -v`) | **PASS** |
| Live Sarvam TTFT / token usage | Real `POST https://api.sarvam.ai/v2/chat/completions` | **BLOCKED / NOT TESTED** |
