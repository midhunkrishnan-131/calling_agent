# Diya AI 2.0 — Sarvam Mock Testing Guide

All Stage 1 Sarvam integration tests run against `MockSarvamProvider` and `httpx.MockTransport` without making real phone calls or connecting to live Sarvam/Vobiz accounts.

## Simulated Scenarios (`MockSarvamProvider`)

- **`success`**: Returns a valid `SarvamTranscriptResponse` fixture.
- **`failure`**: Raises `SarvamClientError` to verify 5xx error handling.
- **`timeout`**: Raises `SarvamTimeoutError` to verify timeout classification.
- **`invalid_response`**: Raises `SarvamInvalidResponseError` to verify malformed response handling.
- **Webhook & Duplicate Events**: `simulate_on_end_webhook` and `/api/v1/integrations/sarvam/webhooks/*` verify HMAC-SHA256 signatures and `EventDeduplicator` idempotency.

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_sarvam_adapter.py tests/test_sarvam_integration.py -v
```
