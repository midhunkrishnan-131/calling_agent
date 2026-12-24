# Diya AI 2.0 — Sarvam AI Integration Architecture (Phase 3)

## End-to-End Voice & Intelligence Flow

```text
Customer
   ↓
Vobiz telephony (existing production boundary — untouched)
   ↓
Sarvam AI voice agent (Samvaad)
   ├── [on_start webhook] ──→ POST /api/v1/integrations/sarvam/webhooks/on-start
   │                              └── Loads PromptManager variables into agent_variables
   ├── [run API tool]     ──→ POST /api/v1/integrations/sarvam/webhooks/tool-query
   │                              └── Queries Diya KnowledgeRetriever (hybrid RAG)
   │                                  Returns grounded facts or controlled fallback
   └── [on_end webhook]   ──→ POST /api/v1/integrations/sarvam/webhooks/on-end
                                  └── Records call status & transcript (deduplicated)
```

## Design Notes

- Because Sarvam Voice Agents handle real-time STT/TTS/LLM orchestration, Diya's intelligence layer integrates via **Sarvam's verified lifecycle hooks** (`on_start` for prompt/context variables, `run` tool webhook for live RAG retrieval, and `on_end` for post-call transcript & status logging).
- `SarvamHttpClient` also provides an async client with `api-subscription-key` auth, configurable timeouts, and safe retries on transient 5xx/network errors for fetching transcripts via Sarvam's Analytics API.
- Secrets (`SARVAM_API_KEY`, `SARVAM_WEBHOOK_SECRET`) are loaded from environment variables only and never exposed in logs or frontend code.
