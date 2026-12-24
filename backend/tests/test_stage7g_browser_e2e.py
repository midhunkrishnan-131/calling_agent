"""Stage 7G: Workstream I - Complete 15-Step Real-Browser Playwright E2E Journey."""

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Generator

import httpx
import pytest
from playwright.sync_api import sync_playwright

BACKEND_DIR = Path(__file__).resolve().parent.parent
BASE_URL = "http://127.0.0.1:8017"
OWNER_USER = "owner_7g"
OWNER_PASS = "Owner7GPass!2026"
VIEWER_USER = "viewer_7g"
VIEWER_PASS = "Viewer7GPass!2026"


@pytest.fixture(scope="module")
def live_server_7g(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    tmp_dir = tmp_path_factory.mktemp("playwright_7g")
    env = os.environ.copy()
    env["SQLITE_DB_PATH"] = str(tmp_dir / "diya_7g.db")
    env["LOCAL_OWNER_BOOTSTRAP_USERNAME"] = OWNER_USER
    env["LOCAL_OWNER_BOOTSTRAP_EMAIL"] = "owner7g@local.dev"
    env["LOCAL_OWNER_BOOTSTRAP_PASSWORD"] = OWNER_PASS

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8017"],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(40):
            try:
                if httpx.get(f"{BASE_URL}/health", timeout=2.0).status_code == 200:
                    break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Live Uvicorn server failed to start for Stage 7G.")
        yield BASE_URL
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_stage7g_workstream_i_complete_15_step_journey(live_server_7g: str, tmp_path: Path) -> None:
    doc_path = tmp_path / "stage7g_guide.txt"
    doc_path.write_text("Stage 7G Test Corp support is open 24/7 with 14-day refunds.", encoding="utf-8")

    console_errors: list[str] = []
    failed_requests: list[str] = []
    server_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
        page.on("requestfailed", lambda req: failed_requests.append(f"{req.method} {req.url}"))
        page.on("response", lambda res: server_5xx.append(f"{res.status} {res.url}") if res.status >= 500 else None)

        # 1-3. Open app, login as Owner, view dashboard
        page.goto(f"{live_server_7g}/dashboard/", wait_until="networkidle")
        page.wait_for_selector("#loginBackdrop.open")
        page.fill("#loginUsername", OWNER_USER)
        page.fill("#loginPassword", OWNER_PASS)
        page.click("#loginSubmitBtn")
        page.wait_for_selector(f"#userRoleBadge:has-text('{OWNER_USER} (owner)')")

        # Create Viewer account while logged in as Owner
        page.click("button.nav-btn[data-page='accounts']")
        page.fill("#acctUsername", VIEWER_USER)
        page.fill("#acctEmail", "viewer7g@local.dev")
        page.fill("#acctPassword", VIEWER_PASS)
        page.select_option("#acctRole", "viewer")
        page.click("#createAccountBtn")
        page.wait_for_selector(f"#accountsContainer td:has-text('{VIEWER_USER}')")

        # 4. Upload knowledge document
        page.click("button.nav-btn[data-page='knowledge']")
        page.set_input_files("#docFile", str(doc_path))
        page.fill("#docTitle", "Stage 7G Guide")
        page.click("#uploadDocBtn")
        page.wait_for_selector("#documentsContainer td:has-text('Stage 7G Guide')")

        # 5. Create FAQ
        page.click("button.nav-btn[data-page='faqs']")
        page.fill("#faqQuestion", "When is Stage 7G Test Corp open?")
        page.fill("#faqAnswer", "Open 24/7 with 14-day refunds.")
        page.click("#createFaqBtn")
        page.wait_for_selector("#faqsContainer td:has-text('When is Stage 7G Test Corp open?')")

        # 6. Create & save prompt version
        page.click("button.nav-btn[data-page='prompts']")
        page.click("#savePromptBtn")
        page.wait_for_selector("#globalSuccess.visible")

        # 7-8. Ask question in AI chat & verify grounded response
        page.click("button.nav-btn[data-page='testing']")
        page.fill("#chatInput", "When is Stage 7G Test Corp open?")
        page.click("#sendChatBtn")
        page.wait_for_selector("#chatLog .chat-bubble.assistant")
        page.wait_for_selector("#groundedBadge:has-text('Grounded')")

        # 9. Evaluation run
        page.click("button.nav-btn[data-page='evaluation']")
        page.click("#runEvalBtn")
        page.wait_for_selector("#evalRunsContainer table")

        # 10-12. Voice simulation create, complete, reload & verify persistence
        page.click("button.nav-btn[data-page='voice']")
        page.click("#voiceCreateBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('CREATED')")
        page.click("#voiceStartBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('LISTENING')")
        page.fill("#voiceUtteranceInput", "When is Stage 7G Test Corp open?")
        page.click("#voiceSendUtteranceBtn")
        page.wait_for_selector("#voiceTranscriptContainer:has-text('When is Stage 7G Test Corp open?')")
        page.click("#voiceHangupBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('COMPLETED')")

        page.reload(wait_until="networkidle")
        page.click("button.nav-btn[data-page='voice']")
        page.wait_for_selector("#voiceSimulationsList table tbody tr")

        # Responsive checks: laptop, tablet, mobile
        for w, h in [(1366, 768), (768, 1024), (390, 844)]:
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(100)
            assert page.evaluate("document.documentElement.scrollWidth > window.innerWidth") is False

        # 13-15. Logout, login as Viewer, verify write controls disabled
        page.set_viewport_size({"width": 1366, "height": 768})
        page.click("#logoutBtn")
        page.wait_for_selector("#loginBackdrop.open")
        page.fill("#loginUsername", VIEWER_USER)
        page.fill("#loginPassword", VIEWER_PASS)
        page.click("#loginSubmitBtn")
        page.wait_for_selector(f"#userRoleBadge:has-text('{VIEWER_USER} (viewer)')")
        assert page.locator("#uploadDocBtn").is_disabled()
        page.click("button.nav-btn[data-page='voice']")
        assert page.locator("#voiceCreateBtn").is_disabled()

        browser.close()

    assert not console_errors
    assert not failed_requests
    assert not server_5xx
