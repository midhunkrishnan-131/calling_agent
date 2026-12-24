# Diya AI 2.0: Local Environment Setup & Backend Startup Report

## 1. Selected Python Environment
- **Selected Environment:** `C:\Users\<user>\OneDrive\Desktop\diya2.0\backend\.venv`
- **Interpreter Path:** `C:\Users\<user>\OneDrive\Desktop\diya2.0\backend\.venv\Scripts\python.exe`
- **Root Cause of `No module named uvicorn`:** The terminal was using the root `.venv` (`C:\Users\<user>\OneDrive\Desktop\diya2.0\.venv`), whereas all project dependencies and previous test suites (`94 passed`) were installed in `backend\.venv`.

## 2. Python Version
- `Python 3.14.7`

## 3. Pip Version
- `pip 26.3.1` (`C:\Users\<user>\OneDrive\Desktop\diya2.0\backend\.venv\Lib\site-packages\pip`)

## 4. Installed Dependencies
Verified in `backend\.venv` from `backend/requirements.txt`:
- `fastapi>=0.115.0,<1.0.0`
- `uvicorn>=0.32.0,<1.0.0` (installed: `uvicorn 0.58.0`)
- `pydantic>=2.9.0,<3.0.0`, `pydantic-settings>=2.6.0,<3.0.0`
- `python-multipart`, `pypdf`, `python-docx`, `argon2-cffi`, `sentence-transformers`, `pytest`, `httpx`, `playwright`

## 5. Missing Dependencies Fixed
- No packages were missing inside `backend\.venv`; `import fastapi, uvicorn` succeeded immediately (`FastAPI and Uvicorn OK`).
- Updated `DEFAULT_BASE_URL` fallback in [frontend/js/api.js](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/frontend/js/api.js) from `http://127.0.0.1:8000` to `http://127.0.0.1:8012` for non-HTTP `file://` fallback safety (when served via FastAPI `/dashboard/`, `window.location.origin` resolves to `http://127.0.0.1:8012`).

## 6. Database Status
- **Storage Backend:** Local SQLite (`backend/data/diya_local.db`, exists = `True`)
- **Readiness Check (`GET /ready`):** `database_ok: true`, `storage_backend: "sqlite"`, `ai_provider: "mock"`, `provider_status: "mock_available"`, `live_inference_verified: false`.
- Existing database records and admin accounts were preserved untouched.

## 7. Backend Startup Command
Run from `C:\Users\<user>\OneDrive\Desktop\diya2.0\backend`:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8012
```

## 8. Backend URL
- `http://127.0.0.1:8012`
- API Docs: `http://127.0.0.1:8012/docs`

## 9. Frontend URL and Startup Command
- **Frontend URL:** `http://127.0.0.1:8012/dashboard/` (mounted directly by FastAPI `StaticFiles` in `backend/app/main.py` — no separate frontend server required).

## 10. Endpoint Verification Results
| Endpoint | Status | Result |
| --- | --- | --- |
| `GET /health` | `200` | `{"status":"healthy","service":"diya-backend"}` |
| `GET /ready` | `200` | `database_ok=true`, `provider_status="mock_available"`, `live_inference_verified=false` |
| `GET /docs` | `200` | OpenAPI / Swagger UI HTML loaded (`38` routes registered) |
| `GET /dashboard/` | `200` | Admin Control Centre HTML loaded |
| `GET /api/v1/voice/simulations` (unauthenticated) | `401` | Protected endpoint fails closed as expected |

## 11. Errors Encountered and Fixes
- `No module named uvicorn` in root `.venv`: Resolved by selecting `backend\.venv\Scripts\python.exe`, where all backend dependencies are installed.

## 12. Remaining Issues
- Live Sarvam AI (`SARVAM_API_KEY`), Vobiz telephony, and production Supabase connections remain intentionally disabled in local development mode (`provider_status="mock_available"`, `live_inference_verified=false`).
