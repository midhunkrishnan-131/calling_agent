# Diya AI 2.0 — Stage 7C: LLM Architecture

## Provider Abstraction (`app/ai/provider_interface.py`)

- `AIProvider` supports `generate_response(system_instructions, messages)` and `generate_stream(...)`, returning `ProviderResponse` with `content`, `provider`, `model`, `latency_ms`, and `usage`.
- Classified exceptions: `AIProviderAuthError`, `AIProviderRateLimitError`, `AIProviderTimeoutError`, `AIProviderError`.
- `ConversationService._build_provider()` selects `MockAIProvider` by default (`AI_PROVIDER=mock`) and `SarvamChatProvider` only when `AI_PROVIDER=sarvam_chat`.
