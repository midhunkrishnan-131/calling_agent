# Diya AI 2.0 — Sarvam Adapter Implementation

## Module Structure (`app/integrations/sarvam/`)

- **`exceptions.py`**: Classified error hierarchy (`SarvamError`, `SarvamAuthError`, `SarvamClientError`, `SarvamTimeoutError`, `SarvamInvalidResponseError`, `WebhookValidationError`).
- **`authentication.py`**: `SarvamAuthProvider` constructs `api-subscription-key` headers from `SARVAM_API_KEY` without logging or exposing secrets.
- **`schemas.py`**: Verified Pydantic models (`SarvamOnStartRequest`, `SarvamToolQueryRequest`, `SarvamOnEndRequest`, `SarvamTranscriptResponse`).
- **`webhook_handler.py`**: `SarvamWebhookHandler`, `verify_sarvam_signature` (HMAC-SHA256), and `EventDeduplicator` (bounded duplicate-delivery guard).
- **`client.py`**: `SarvamHttpClient` with configurable timeouts (`SARVAM_TIMEOUT_SECONDS`), safe retries (`SARVAM_MAX_RETRIES`) on transient 5xx/timeouts, and strict JSON/schema validation.
- **`adapter.py`**: `SarvamConversationAdapter` connecting `PromptManager` (`on_start` variables), `KnowledgeRetriever` (`run` tool lookup), and `ContextManager` (`on_end` transcript ingestion), plus `MockSarvamProvider`.
