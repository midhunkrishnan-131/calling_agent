# Stage 7J: Deployment Architecture

## 1. Component Assessment
- **Containerizable Now (Single-Worker):** FastAPI backend (`backend/app/main.py`), static Admin Dashboard (`frontend/` mounted at `/dashboard`), SQLite persistence (`backend/data/`), `MockAIProvider` / `SarvamChatProvider`, `HashingEmbeddingProvider`, Voice Simulation (`simulated: true`), and local Monitoring/Logging.
- **Requires Future Externalization (Multi-Worker / Prod):** SQLite -> PostgreSQL/Supabase (`STORAGE_BACKEND=supabase`), in-memory `LoginRateLimiter` / `APIMetricsCollector` / `InterruptionManager` -> shared store, and `SARVAM_API_KEY` / Vobiz credentials.

## 2. Target Containerized Architecture

```mermaid
flowchart LR
  User["Admin / Browser"] --> Proxy["Reverse Proxy (Caddy/Nginx HTTPS)"]
  Proxy -->|"/* & /dashboard/* & /api/*"| Backend["FastAPI Container (uvicorn:8012, non-root diya)"]
  Backend --> Vol["Persistent Volume (/app/backend/data/diya_local.db)"]
  Backend -.->|"Future Opt-in"| Sarvam["Sarvam AI API"]
```
