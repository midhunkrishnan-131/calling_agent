# Diya AI 2.0 (calling_agent)

Diya is an AI calling agent backend with an admin dashboard. It answers callers from a knowledge base you upload, logs calls and leads, and measures answer quality. After installing the dependencies, it can run locally without AI API credentials (mock AI provider and SQLite), and can switch to Sarvam AI for chat and outbound calling, and to Supabase for storage.

[Features](#features) · [Quick Start](#quick-start-windows-powershell) · [Docker](#docker) · [Environment Variables](#environment-variables) · [Tests](#tests) · [Documentation](#documentation)

---

## Features

- **Conversation engine**: versioned prompts, conversation memory and a pluggable AI provider (`mock` or `sarvam_chat`).
- **Knowledge base and RAG**: upload PDF, DOCX or TXT, chunk it, and answer with hybrid keyword and semantic retrieval, reranking and grounding checks.
- **Calls and leads**: list, dial, update, sync and delete calls, with recordings, through `/api/v1/calls`.
- **Voice simulation**: call lifecycle, silence and interruption handling under `/api/v1/voice`.
- **Sarvam AI integration**: chat provider, outbound calls, webhook HMAC validation, retries and a mock provider for tests.
- **Evaluation**: test datasets, heuristic metrics, regression run comparison and an unanswered-question to FAQ workflow.
- **Monitoring**: health checks, LLM observability and an error log.
- **Auth**: Argon2id passwords, hashed session tokens, `HttpOnly` cookies, CSRF checks, login rate limiting and `owner` / `admin` / `viewer` roles.
- **Admin dashboard**: overview, knowledge base, FAQ manager, prompt manager, conversation testing, quality and evaluation, accounts and audit.

---

## Tech Stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic Settings |
| Storage | SQLite by default, Supabase optional |
| AI | Mock provider, Sarvam AI chat and calling |
| Retrieval | Local hashing embeddings, sentence-transformers, hybrid retrieval |
| Documents | pypdf, python-docx |
| Frontend | Static HTML, CSS and JavaScript dashboard served at `/dashboard` |
| Tests | pytest, Playwright for browser end-to-end tests |
| Deploy | Docker, Docker Compose, GitHub Actions CI |

---

## Quick Start (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium     # only needed for browser tests
Copy-Item .env.example .env               # optional, defaults run offline
```

Create the first owner account. You'll be asked for a password:

```powershell
python -m app.auth.bootstrap --username owner --email owner@local.dev
```

Start the server:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Dashboard: http://127.0.0.1:8000/dashboard/
- API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

### Docker

From the repository root, with Docker running:

```bash
docker compose up -d --build
docker compose ps
```

On a new installation, create the first owner inside the running container. The command prompts for a password rather than including it on the command line:

```bash
docker compose exec diya-backend python -m app.auth.bootstrap --username owner --email owner@local.dev
```

Sign in using the username and password you chose.

- Dashboard: [http://127.0.0.1:8012/dashboard/](http://127.0.0.1:8012/dashboard/)
- Interactive API docs: [http://127.0.0.1:8012/docs](http://127.0.0.1:8012/docs)
- Health check: [http://127.0.0.1:8012/health](http://127.0.0.1:8012/health)

The Compose configuration binds the service to the local machine, uses mock AI and SQLite, and persists the database in the `diya_sqlite_data` named volume. `docker compose down` stops the service without removing that volume; avoid `docker compose down -v` unless you intend to delete the stored data.

### Local mode and live services

The default setup is for development and testing. Mock responses and simulated voice behavior are not evidence of a real phone call or live model inference. Sarvam outbound calling is disabled by default; enabling live calling requires the appropriate provider configuration and may incur charges. Local hashing embeddings also have limited semantic matching, and the in-process login rate limiter is not shared across workers. See [local known issues](docs/LOCAL_KNOWN_ISSUES.md) for details.

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env`. `backend/.env.isolated.example` and `backend/.env.production.example` are templates for other setups. Never commit real values.

| Name | Purpose |
| --- | --- |
| `APP_NAME`, `APP_ENV`, `DEBUG`, `LOG_LEVEL` | App and logging settings |
| `STORAGE_BACKEND`, `SQLITE_DB_PATH` | `sqlite` (default) or `supabase`, and the SQLite file path |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET` | Supabase storage |
| `CORS_ORIGINS` | Allowed origins |
| `AI_PROVIDER` | `mock` (default) or `sarvam_chat` |
| `SESSION_TTL_SECONDS`, `COOKIE_SECURE` | Session settings |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCKOUT_SECONDS` | Login rate limiting |
| `LOCAL_OWNER_BOOTSTRAP_USERNAME`, `LOCAL_OWNER_BOOTSTRAP_EMAIL`, `LOCAL_OWNER_BOOTSTRAP_PASSWORD` | Optional first owner account |
| `SARVAM_API_KEY`, `SARVAM_WEBHOOK_SECRET`, `SARVAM_BASE_URL` | Sarvam AI access |
| `SARVAM_ORG_ID`, `SARVAM_WORKSPACE_ID`, `SARVAM_APP_ID`, `SARVAM_CAMPAIGN_ID` | Sarvam account and campaign |
| `SARVAM_TIMEOUT_SECONDS`, `SARVAM_MAX_RETRIES`, `SARVAM_OUTBOUND_ENABLED`, `SARVAM_SYNC_SECONDS` | Sarvam request and calling behavior |

---

## Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

CI runs the backend suite in offline mock mode and skips the browser end-to-end tests (`test_playwright_e2e.py`, `test_stage7f1_frontend_qa.py`, `test_stage7g_browser_e2e.py`).

---

## Project Structure

```text
calling_agent/
├── backend/
│   ├── app/
│   │   ├── main.py          FastAPI app, routers, /dashboard mount
│   │   ├── api/routes/      health, auth, diya, knowledge, evaluation, sarvam, voice, monitoring, calls
│   │   ├── ai/              Conversation engine, prompts, providers
│   │   ├── knowledge/       Extraction, chunking, embeddings, retrieval, reranking
│   │   ├── voice/           Call lifecycle, silence and interruption handling
│   │   ├── integrations/sarvam/  Sarvam AI client and adapters
│   │   ├── evaluation/      Datasets and metrics
│   │   ├── monitoring/      Observability
│   │   ├── auth/            Passwords, sessions, RBAC, bootstrap CLI
│   │   ├── repositories/    SQLite and Supabase storage
│   │   ├── services/, schemas/, core/
│   ├── sql/                 Supabase schema scripts
│   ├── tests/
│   └── requirements.txt
├── frontend/                Admin dashboard (HTML, CSS, JS)
├── docs/                    Architecture, setup, API and test reports
├── Dockerfile
└── docker-compose.yml
```

---

## Documentation

Start with [docs/LOCAL_SETUP_GUIDE.md](docs/LOCAL_SETUP_GUIDE.md), [docs/LOCAL_ARCHITECTURE.md](docs/LOCAL_ARCHITECTURE.md), [docs/backend-api-reference.md](docs/backend-api-reference.md) and [docs/LOCAL_KNOWN_ISSUES.md](docs/LOCAL_KNOWN_ISSUES.md). The rest of `docs/` covers RAG, evaluation, Sarvam contracts, Supabase readiness and test reports.
