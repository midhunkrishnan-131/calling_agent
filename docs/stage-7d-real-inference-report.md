# Stage 7D: Real Inference Report

## 1. Environment & Credential Verification

| Check | Result | Notes |
| --- | --- | --- |
| `SARVAM_API_KEY` env var | Not set (`False`) | Checked without printing or exposing any secret values |
| `backend/.env` | Absent (`False`) | No local `.env` file present |
| `backend/.env.isolated` | Absent (`False`) | No isolated `.env` file present |
| Configured provider (`Settings.ai_provider`) | `mock` (default) / `sarvam_chat` (opt-in) | Configured in `backend/app/core/config.py` |
| Configured model (`Settings.llm_model`) | `sarvam-105b-conversations` | Target endpoint: `POST https://api.sarvam.ai/v2/chat/completions` |
| Real inference status | **BLOCKED / NOT TESTED** | Cannot execute live Sarvam Chat API calls without `SARVAM_API_KEY` |

## 2. Separation of Results

| Validation Scope | Status | Execution Mode |
| --- | --- | --- |
| Stage 7C + 7D `SarvamChatProvider` & RAG+LLM suite | **PASS** (`74 passed in 17.81s`) | Isolated local `httpx.MockTransport` + SQLite `tmp_path` |
| Real Sarvam Chat API inference | **BLOCKED / NOT TESTED** | Requires `SARVAM_API_KEY` in `backend/.env` or environment |
| Live Vobiz / outbound voice calls | **NOT TESTED** | Explicitly prohibited in Stage 7D |
| Production Supabase / production config | **UNTOUCHED** | Explicitly prohibited in Stage 7D |

## 3. Verified Adapter Capabilities (Mock Transport)

The following capabilities of `backend/app/ai/sarvam_chat_provider.py` (`SarvamChatProvider`) were verified against `httpx.MockTransport`:
- Request construction with `api-subscription-key` header, `model`, `messages`, `temperature`, `max_tokens`, and `stream`.
- System prompt + retrieved RAG evidence + conversation history transmission.
- Streaming SSE parsing (`generate_stream`) and non-streaming JSON parsing (`generate`).
- Timeout, 401/403 authentication failure, 429 rate-limit, 5xx unavailability, and malformed payload error handling without silent fallback to `MockAIProvider`.
- Observability tracking via `LLMObservabilityTracker` (`backend/app/ai/llm_observability.py`).

## 4. Next Step to Unblock Real Inference

Supply a valid development `SARVAM_API_KEY` via environment variable or `backend/.env` with `AI_PROVIDER=sarvam_chat`, then re-run real inference smoke checks against `POST https://api.sarvam.ai/v2/chat/completions`.
