# Diya AI 2.0 — Backend Local Setup Guide (Windows PowerShell)

This guide explains how to set up, install, run, and test the Diya AI 2.0 FastAPI backend locally on Windows PowerShell without Supabase, Sarvam AI, or Vobiz credentials.

## Prerequisites

- **Python 3.12+** (verified on **Python 3.14.7**)
- **Windows PowerShell**
- `pip` and `venv` (included with standard Python)

> [!IMPORTANT]
> `requirements.txt` lives inside the `backend\` directory (`backend\requirements.txt`), **not** in the repository root. Always `cd backend` first, or pass `-r backend\requirements.txt` if running from the repository root.

---

## 1. Open PowerShell in the `backend` Directory

From the repository root (`c:\Users\<user>\OneDrive\Desktop\diya2.0`):

```powershell
cd backend
```

## 2. Create and Activate the Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, allow local scripts for the current session only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 3. Install Dependencies

With `( .venv )` active inside `backend\`:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*(Alternative if you are in the repository root instead of `backend\`:)*

```powershell
pip install -r .\backend\requirements.txt
```

## 4. Configure Environment Variables (Optional)

Copy `.env.example` to `.env` inside `backend\` if you want to customize local settings:

```powershell
Copy-Item .env.example .env
```

Default values work out of the box with no external credentials.

## 5. Start the Backend Server

From inside `backend\` with the virtual environment activated:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Once running:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`
- Diya status: `http://127.0.0.1:8000/api/v1/diya/status`

## 6. Run the Test Suite

From inside `backend\`:

```powershell
pytest -v
```

## 7. Quick Endpoint Verification (PowerShell)

With the server running in another PowerShell window:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -Method Get
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/diya/status" -Method Get
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/diya/test-message" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"message": "Hello Diya", "session_id": "test-session-001"}'
```
