# Stage 7J: Dockerfile & .dockerignore Review

## 1. Dockerfile Design ([Dockerfile](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/Dockerfile))
- **Multi-Stage Build:** `python:3.12-slim` builder stage creates `/opt/venv` from `backend/requirements.txt`; runtime stage copies only `/opt/venv`, `backend/`, and `frontend/`.
- **Non-Root User:** Runs as `diya` (`UID 10001`, `GID 10001`).
- **Health Check:** Built-in `HEALTHCHECK` calling `http://127.0.0.1:8012/health`.
- **No Secrets:** Zero `.env` files, keys, or tokens baked into image layers.

## 2. `.dockerignore` ([.dockerignore](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/.dockerignore))
Excludes `.git/`, `.venv/`, `backend/.venv/`, `.env`, `backend/.env*`, `backend/data/*.db*`, `backend/data/backups/`, `__pycache__/`, `.pytest_cache/`, and `docs/`.
