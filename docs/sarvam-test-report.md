# Diya AI 2.0 — Sarvam Integration Test Report

**Test Mode:** Local mock & recorded HTTP fixtures (`httpx.MockTransport` + FastAPI `TestClient`). No real outbound calls or live Sarvam/Vobiz requests were made.

## Test Results

| Test Case | Status | Verified Behaviour |
| --- | --- | --- |
| Mock Sarvam HTTP request + 5xx retry | **PASS** | `SarvamHttpClient` sends `api-subscription-key`, retries transient 503, returns parsed JSON; `repr(config)` hides secrets. |
| Provider timeout & malformed JSON | **PASS** | `httpx.ReadTimeout` and invalid JSON raise `SarvamClientError`; missing API key raises `SarvamAuthError`. |
| `on_start` webhook + prompt variables | **PASS** | Returns `agent_variables` populated from `PromptManager`. |
| Mid-call `tool-query` with missing knowledge | **PASS** | Returns `grounded: false` and safe fallback instruction. |
| Mid-call `tool-query` with RAG match | **PASS** | Returns `grounded: true` with retrieved FAQ facts and source attribution. |
| `on_end` webhook & duplicate event guard | **PASS** | Records transcript turns on first delivery; second delivery returns `duplicate: true`. |
| Invalid webhook signature & payload | **PASS** | Bad HMAC signature returns `401 WEBHOOK_VALIDATION_ERROR`; blank fields return `422 VALIDATION_ERROR`. |
| Live Sarvam / Vobiz end-to-end call | **NOT TESTED** | Blocked pending account credentials and staging workspace access (prohibited in Stage 1). |
