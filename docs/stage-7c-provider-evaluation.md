# Diya AI 2.0 — Stage 7C: Provider Evaluation

## Verified Sarvam Chat Completions API (`docs.sarvam.ai`)

- **Endpoint:** `POST https://api.sarvam.ai/v2/chat/completions` (OpenAI-compatible; distinct from Sarvam Voice Agents / Samvaad).
- **Verified Parameters:** `model` (`sarvam-105b-conversations` / `sarvam-105b`), `messages` (`system`, `user`, `assistant`), `temperature`, `max_tokens`, `stream` (`false` / `true` SSE).
- **Auth:** `api-subscription-key` header via `SarvamAuthProvider`.
- **Usage Accounting:** Root-level `usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`).
