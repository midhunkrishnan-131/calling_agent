# Stage 7G: Failure & Recovery Report

## 1. Simulated Failure Scenarios (`test_7g_workstream_g_failure_and_recovery` + Stage 7C/7E/7F suites)

| Failure Scenario | Expected Behaviour | Observed Result |
| --- | --- | --- |
| Neural embedding model unavailable | Fall back cleanly to `HashingEmbeddingProvider` | **PASS** (256-dim vector returned) |
| Sarvam Chat timeout | Raise `AIProviderTimeoutError` cleanly | **PASS** |
| Sarvam Chat 401 auth error | Raise `AIProviderError` cleanly (no secret leak) | **PASS** |
| Sarvam Chat 429 rate limit | Raise `AIProviderError` cleanly | **PASS** |
| Malformed Sarvam response | Raise `AIProviderError` cleanly | **PASS** |
| Invalid/unavailable SQLite path | `GET /ready` returns `status="degraded"`, `database_ok=false` | **PASS** (`200` degraded payload, no 500 crash) |
| Invalid/empty/corrupt upload | Rejected with validation error, no partial DB rows | **PASS** |
| Unauthenticated / CSRF / Viewer mutation | Fail closed (`401` / `403`) | **PASS** |
