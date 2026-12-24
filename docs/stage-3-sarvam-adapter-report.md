# Diya AI 2.0 — Stage 3 Sarvam Adapter Report

## Improvements & Verification

- **Exponential Backoff (`app/integrations/sarvam/client.py`, `config.py`)**: Added `backoff_base_seconds` exponential delay (`backoff_base_seconds * 2^(attempt - 1)`) on transient 5xx, `httpx.TimeoutException`, and `httpx.TransportError` retries.
- **Error Classification (`app/integrations/sarvam/exceptions.py`)**: Clean separation of `SarvamAuthError`, `SarvamTimeoutError`, `SarvamInvalidResponseError`, `SarvamClientError`, and `WebhookValidationError`.
- **Verified Contracts Preserved:** `on_start`, `run` (`tool-query`), `on_end`, Analytics Transcript API, and HMAC-SHA256 webhook validation all verified with `httpx.MockTransport` and `MockSarvamProvider`.
