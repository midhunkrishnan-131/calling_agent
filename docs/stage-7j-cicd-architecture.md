# Stage 7J: CI/CD Architecture

## 1. GitHub Actions Workflow ([.github/workflows/ci.yml](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/.github/workflows/ci.yml))
- **Triggers:** `push` and `pull_request` on `main` and `dev/*`.
- **Environment:** Safe offline mock mode (`APP_ENV=development`, `STORAGE_BACKEND=sqlite`, `AI_PROVIDER=mock`).
- **Steps:**
  1. Python 3.12 setup & `pip install -r backend/requirements.txt`
  2. `python -m compileall -q app` + `pip check`
  3. `pytest -v` (excluding browser E2E suites)
  4. `docker compose config -q`
  5. `docker build -t diya-backend:ci-check .`
- **Safety:** Never pushes images (`docker push` omitted) and never deploys to staging or production.
