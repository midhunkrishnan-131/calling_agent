# Diya AI 2.0 — Stage 3 Failure Test Report

**Status:** **PASS** (`53 passed, 0 failed` across full `pytest -v` suite)

| Failure Scenario | Status | Verified Outcome |
| --- | --- | --- |
| Sarvam timeout | **PASS** | Retries with exponential backoff then raises `SarvamTimeoutError`. |
| Sarvam unavailable (`ConnectError`) | **PASS** | Retries then raises `SarvamClientError` (`failed to connect`). |
| Invalid Sarvam response payload | **PASS** | Malformed JSON raises `SarvamInvalidResponseError`. |
| Malformed webhook / invalid HMAC | **PASS** | Returns `422 VALIDATION_ERROR` / `401 WEBHOOK_VALIDATION_ERROR`. |
| Duplicate webhook (`on_start`, `on_end`) | **PASS** | Second delivery returns `duplicate: true` without re-processing. |
| Empty AI response | **PASS** | Returns `502 INVALID_AI_RESPONSE`. |
| RAG returns no relevant documents | **PASS** | Returns `grounded: false` controlled fallback without inventing facts. |
| Database unavailable (`OperationalError`) | **PASS** | Returns sanitized `500 INTERNAL_SERVER_ERROR` without exposing DB path or traceback. |
| Missing conversation context | **PASS** | New session starts cleanly; blank `session_id` rejected (`400`/`422`). |
| Invalid prompt configuration | **PASS** | Blank prompt field rejected (`422 VALIDATION_ERROR`). |
| Concurrent conversations (10 sessions) | **PASS** | Zero cross-session leakage or errors. |
| Unexpected exceptions | **PASS** | Sanitized `500 INTERNAL_SERVER_ERROR` JSON without stack trace. |
