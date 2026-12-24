# Diya AI 2.0 — Stage 2 RBAC Permission Matrix

| Endpoint / Capability | `owner` | `admin` | `viewer` | Unauthenticated |
| --- | :---: | :---: | :---: | :---: |
| `GET /health` | Allow | Allow | Allow | Allow |
| `POST /api/v1/auth/login` | Allow | Allow | Allow | Allow (rate-limited) |
| `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` | Allow | Allow | Allow | `401` |
| `GET /api/v1/auth/accounts`, `POST /api/v1/auth/accounts` | Allow | `403` | `403` | `401` |
| `GET /api/v1/auth/audit-logs` | Allow | `403` | `403` | `401` |
| `GET` Knowledge / FAQs / Prompts / Sessions / Evaluation | Allow | Allow | Allow | `401` |
| `POST /api/v1/knowledge/search` (read-only) | Allow | Allow | Allow | `401` |
| `POST/PATCH/DELETE` Knowledge / FAQs / Prompts / Chat / Eval | Allow | Allow | `403` | `401` |
| `POST /api/v1/integrations/sarvam/webhooks/*` | — | — | — | HMAC-SHA256 verified |
