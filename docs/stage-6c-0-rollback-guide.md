# Diya AI 2.0 — Stage 6C-0: Rollback Guide to `v0.5.0-local-rc1`

To restore the exact original local release candidate at any time:

```powershell
cd c:\Users\<user>\OneDrive\Desktop\diya2.0
git checkout v0.5.0-local-rc1
```

Or to reset `main` back to the release candidate tag:

```powershell
git checkout main
```

Then start the local SQLite backend as usual:

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
