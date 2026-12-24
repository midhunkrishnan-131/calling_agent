# Diya AI 2.0 — Stage 6B: Voice Integration Architecture (Sarvam & Vobiz)

## 1. End-to-End Voice Flow

```mermaid
sequenceDiagram
    participant C as "Customer"
    participant V as "Vobiz Telephony"
    participant S as "Sarvam AI (Samvaad)"
    participant F as "Diya 2.0 FastAPI"

    C->>V: Inbound / Outbound Call
    V->>S: SIP / Audio Stream
    S->>F: POST /webhooks/on-start (HMAC-SHA256)
    F-->>S: agent_variables (PromptManager)
    S->>F: POST /webhooks/tool-query (mid-call run tool)
    F-->>S: Grounded answer_context + sources (or controlled fallback)
    S->>C: Spoken Response
    S->>F: POST /webhooks/on-end (status, duration, transcript)
    F-->>S: 200 OK (deduplicated, logged to ContextManager)
```

## 2. Boundary & Reliability Design

| Component | Responsibility | Label |
| --- | --- | --- |
| Vobiz Telephony | PSTN/SIP trunking, DID routing, carrier CDRs; **no changes** in Diya 2.0 | **Verified** |
| Sarvam AI (`Samvaad`) | STT/TTS, turn-taking, `on_start`, mid-call `run` tool, `on_end`, Analytics Transcript API | **Verified** |
| Session Context | Keyed by Sarvam `interaction_id`; `on_end` transcript persisted via `ContextManager` | **Proposed** |
| Timeouts & Retries | `SarvamHttpClient` uses `SARVAM_TIMEOUT_SECONDS` + exponential backoff on 5xx/timeouts | **Verified** |
| Duplicate Webhooks | `EventDeduplicator` prevents double-processing; move to persistent store for multi-worker prod | **Proposed** |
| Rollback Mechanism | Keep existing Supabase Edge Functions intact; repoint Sarvam webhook URLs back if errors > 1% | **Proposed** / **Requires explicit approval** |
