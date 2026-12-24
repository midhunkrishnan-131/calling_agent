# Stage 7J: Docker Compose Architecture

## 1. Service Topology ([docker-compose.yml](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/docker-compose.yml))
- **Service:** `diya-backend` (built from `.`)
- **Port Binding:** `127.0.0.1:8012:8012` (bound to localhost only)
- **Persistence:** Named volume `diya_sqlite_data` mounted at `/app/backend/data`
- **Network:** Isolated bridge network `diya_internal`
- **Healthcheck & Restart:** `restart: unless-stopped`, `/health` check every `30s`
- **Static Validation:** `docker compose config -q` passed (`OK`).
- **No Extra Services:** No Redis or PostgreSQL containers added, matching the current single-worker SQLite architecture.
