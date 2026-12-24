# Stage 7G: Browser E2E Test Report

## 1. 15-Step Playwright Journey (`tests/test_stage7g_browser_e2e.py`)
Executed in headless Chromium against an isolated Uvicorn server (`127.0.0.1:8017`) and temporary SQLite DB:
1. Opened `/dashboard/` -> Login modal visible.
2. Logged in as Owner (`owner_7g`) and created Viewer (`viewer_7g`).
3. Uploaded `stage7g_guide.txt` -> verified in Knowledge table.
4. Created FAQ -> verified in FAQ table.
5. Saved prompt configuration -> verified success alert.
6. Sent chat question -> verified grounded assistant response.
7. Ran evaluation -> verified run table populated.
8. Created, started, sent utterance, and hung up Voice Simulation -> verified `COMPLETED` state.
9. Reloaded page -> verified persisted simulation record in `#voiceSimulationsList`.
10. Verified `0` horizontal overflow at `1920x1080`, `1366x768`, `768x1024`, and `390x844`.
11. Logged out and logged in as Viewer -> verified `#uploadDocBtn` and `#voiceCreateBtn` disabled.

## 2. Browser Telemetry
- Unexpected console errors: **`0`**
- Failed network requests (`requestfailed`): **`0`**
- HTTP `5xx` responses: **`0`**
