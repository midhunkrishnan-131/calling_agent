# Diya AI 2.0 — Local Setup Guide

Follow these steps to set up and run Diya AI 2.0 locally on Windows PowerShell without Supabase, Sarvam AI, or Vobiz credentials.

## 1. Prerequisites

- Python 3.12+ (verified on Python 3.14.7)
- Git and Windows PowerShell

## 2. Create Virtual Environment & Install Dependencies

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium
```

## 3. Configure Environment (Optional)

```powershell
Copy-Item .env.example .env
```

No production credentials are required; defaults run in local `mock` + SQLite mode (`backend/data/diya_local.db`).

## 4. Bootstrap First Local Owner Account

Never use a predictable default password. Run the interactive CLI bootstrap:

```powershell
python -m app.auth.bootstrap --username owner --email owner@local.dev
```

*(You will be prompted securely for a password of at least 8 characters.)*

## 5. Start the Backend & Admin Dashboard

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Admin Dashboard:** `http://127.0.0.1:8000/dashboard/`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/health`

## 6. Run the Automated Test Suite

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
