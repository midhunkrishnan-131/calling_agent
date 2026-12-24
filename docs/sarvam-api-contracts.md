# Diya AI 2.0 — Sarvam Integration API Contracts

Base URL (local): `http://127.0.0.1:8000/api/v1/integrations/sarvam`

All endpoints verify `x-sarvam-signature` (HMAC-SHA256) when `SARVAM_WEBHOOK_SECRET` is configured.

## 1. `on_start` Webhook
`POST /api/v1/integrations/sarvam/webhooks/on-start`

Request:
```json
{
  "interaction_id": "call-001",
  "caller_number": "+919000000000",
  "language_name": "English",
  "agent_variables": {}
}
```

Response (`200 OK`):
```json
{
  "success": true,
  "duplicate": false,
  "interaction_id": "call-001",
  "agent_variables": {
    "diya_identity": "...",
    "diya_business_info": "...",
    "diya_tone": "...",
    "diya_safety_rules": "...",
    "diya_language": "English"
  }
}
```

## 2. Mid-Call `run` Tool Query
`POST /api/v1/integrations/sarvam/webhooks/tool-query`

Request:
```json
{
  "interaction_id": "call-001",
  "query": "Veloce support hours",
  "category": null
}
```

Response (`200 OK`):
```json
{
  "success": true,
  "grounded": true,
  "answer_context": "Question: What are Veloce support hours?\nAnswer: Support is open 9 AM to 6 PM IST.",
  "sources": [
    {
      "document_id": "doc-...",
      "chunk_id": "doc-...::chunk-0",
      "title": "What are Veloce support hours?",
      "score": 0.72
    }
  ]
}
```

## 3. `on_end` Webhook
`POST /api/v1/integrations/sarvam/webhooks/on-end`

Request:
```json
{
  "interaction_id": "call-001",
  "status": "completed",
  "duration": 42.5,
  "final_agent_variables": {},
  "interaction_transcript": [
    {"turn_id": 1, "role": "user", "content": "Support hours?"},
    {"turn_id": 2, "role": "assistant", "content": "9 AM to 6 PM IST."}
  ]
}
```
