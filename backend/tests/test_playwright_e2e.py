"""Real Chromium Playwright E2E, RBAC, responsive, and performance tests."""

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
BASE_URL = "http://127.0.0.1:8015"
OWNER_USER = "e2e_owner"
OWNER_PASS = "OwnerE2EPass!2026"


@pytest.fixture(scope="module")
def live_server(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    tmp_dir = tmp_path_factory.mktemp("playwright_e2e")
    env = os.environ.copy()
    env["SQLITE_DB_PATH"] = str(tmp_dir / "diya_e2e.db")
    env["LOCAL_OWNER_BOOTSTRAP_USERNAME"] = OWNER_USER
    env["LOCAL_OWNER_BOOTSTRAP_EMAIL"] = "owner@e2e.local"
    env["LOCAL_OWNER_BOOTSTRAP_PASSWORD"] = OWNER_PASS

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8015",
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(40):
            try:
                r = httpx.get(f"{BASE_URL}/health", timeout=2.0)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Live Uvicorn server failed to start for Playwright E2E.")
        yield BASE_URL
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_playwright_full_e2e_rbac_and_responsive(
    live_server: str, tmp_path: Path
) -> None:
    sample_txt = tmp_path / "e2e_guide.txt"
    sample_txt.write_text(
        "Aetheris Cloud offers 24/7 enterprise support and 99.95% uptime.",
        encoding="utf-8",
    )

    console_errors: list[str] = []
    unexpected_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error"
            and "401" not in msg.text
            and "403" not in msg.text
            else None,
        )
        page.on(
            "response",
            lambda res: unexpected_5xx.append(f"{res.status} {res.url}")
            if res.status >= 500
            else None,
        )

        # 1. Open dashboard without authentication -> Login modal visible
        t0 = time.perf_counter()
        page.goto(f"{live_server}/dashboard/", wait_until="networkidle")
        load_ms = round((time.perf_counter() - t0) * 1000, 2)
        assert page.locator("#loginBackdrop.open").is_visible()

        # 2. Login as Owner
        page.fill("#loginUsername", OWNER_USER)
        page.fill("#loginPassword", OWNER_PASS)
        page.click("#loginSubmitBtn")
        page.wait_for_selector("#userRoleBadge:has-text('e2e_owner (owner)')")
        assert not page.locator("#loginBackdrop.open").is_visible()

        # 3. Page refresh preserves session via HttpOnly cookie
        page.reload(wait_until="networkidle")
        page.wait_for_selector("#userRoleBadge:has-text('e2e_owner (owner)')")

        # 4. Upload a knowledge document
        page.click("button.nav-btn[data-page='knowledge']")
        page.set_input_files("#docFile", str(sample_txt))
        page.fill("#docTitle", "Aetheris Cloud Guide")
        page.click("#uploadDocBtn")
        page.wait_for_selector("#documentsContainer td:has-text('Aetheris Cloud Guide')")

        # 5. Create and edit FAQ
        page.click("button.nav-btn[data-page='faqs']")
        page.fill("#faqQuestion", "What is Aetheris Cloud refund policy?")
        page.fill("#faqAnswer", "30-day money-back guarantee.")
        page.click("#createFaqBtn")
        page.wait_for_selector("#faqsContainer td:has-text('What is Aetheris Cloud refund policy?')")

        # Edit FAQ via modal
        page.click("#faqsContainer button:has-text('Edit')")
        page.wait_for_selector("#modalBackdrop.open")
        page.locator("#modalBody textarea").fill("30-day full money-back guarantee.")
        page.click("#modalActions button:has-text('Save Changes')")
        page.wait_for_selector("#faqsContainer td:has-text('30-day full money-back guarantee.')")

        # 6. Prompt Manager preview & save
        page.click("button.nav-btn[data-page='prompts']")
        page.fill("#promptBusiness", "Diya assists Aetheris Cloud customers.")
        page.click("#previewPromptBtn")
        page.wait_for_selector("#promptPreviewBox:has-text('Aetheris Cloud')")
        page.click("#savePromptBtn")
        page.wait_for_selector("#globalSuccess.visible")

        # 7. Conversation testing (grounded RAG + session history)
        page.click("button.nav-btn[data-page='testing']")
        page.fill("#chatInput", "What is Aetheris Cloud refund policy?")
        page.click("#sendChatBtn")
        page.wait_for_selector("#chatLog .chat-bubble.assistant:has-text('30-day full money-back guarantee')")
        page.wait_for_selector("#groundedBadge:has-text('Grounded')")

        # 8. Quality & Evaluation run
        page.click("button.nav-btn[data-page='evaluation']")
        page.click("#runEvalBtn")
        page.wait_for_selector("#evalRunsContainer table")

        # 9. Owner creates Admin and Viewer accounts & checks Audit Logs
        page.click("button.nav-btn[data-page='accounts']")
        page.fill("#acctUsername", "e2e_admin")
        page.fill("#acctEmail", "admin@e2e.local")
        page.fill("#acctPassword", "AdminE2EPass!2026")
        page.select_option("#acctRole", "admin")
        page.click("#createAccountBtn")
        page.wait_for_selector("#accountsContainer td:has-text('e2e_admin')")

        page.fill("#acctUsername", "e2e_viewer")
        page.fill("#acctEmail", "viewer@e2e.local")
        page.fill("#acctPassword", "ViewerE2EPass!2026")
        page.select_option("#acctRole", "viewer")
        page.click("#createAccountBtn")
        page.wait_for_selector("#accountsContainer td:has-text('e2e_viewer')")
        page.wait_for_selector("#auditLogsContainer td:has-text('ACCOUNT_CREATE')")

        # 10. Responsive viewports check (Laptop, Tablet, Mobile)
        for width, height in [(1280, 800), (768, 1024), (375, 812)]:
            page.set_viewport_size({"width": width, "height": height})
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > document.documentElement.clientWidth"
            )
            assert not overflow, f"Horizontal overflow at {width}x{height}"
        assert page.locator("#mobileMenuBtn").is_visible()

        # 11. Logout -> Login modal reappears
        page.set_viewport_size({"width": 1440, "height": 900})
        page.click("#logoutBtn")
        page.wait_for_selector("#loginBackdrop.open")

        # 12. Login as Admin -> Accounts & Audit hidden, direct API returns 403
        page.fill("#loginUsername", "e2e_admin")
        page.fill("#loginPassword", "AdminE2EPass!2026")
        page.click("#loginSubmitBtn")
        page.wait_for_selector("#userRoleBadge:has-text('e2e_admin (admin)')")
        assert not page.locator("#navAccountsBtn").is_visible()
        admin_audit_status = page.evaluate(
            "async () => (await fetch('/api/v1/auth/audit-logs', {credentials:'include'})).status"
        )
        assert admin_audit_status == 403

        # 13. Logout and Login as Viewer -> read-only UI, direct API write returns 403
        page.click("#logoutBtn")
        page.wait_for_selector("#loginBackdrop.open")
        page.fill("#loginUsername", "e2e_viewer")
        page.fill("#loginPassword", "ViewerE2EPass!2026")
        page.click("#loginSubmitBtn")
        page.wait_for_selector("#userRoleBadge:has-text('e2e_viewer (viewer)')")
        page.click("button.nav-btn[data-page='faqs']")
        assert page.locator("#createFaqBtn").is_disabled()
        viewer_write_status = page.evaluate(
            """async () => {
                const csrf = document.cookie.split(';').map(s=>s.trim()).find(s=>s.startsWith('diya_csrf='))?.split('=')[1] || '';
                const r = await fetch('/api/v1/knowledge/faqs', {
                    method: 'POST',
                    credentials: 'include',
                    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
                    body: JSON.stringify({question: 'Bypass?', answer: 'No.'})
                });
                return r.status;
            }"""
        )
        assert viewer_write_status == 403

        browser.close()

    assert not console_errors, f"Unexpected console errors: {console_errors}"
    assert not unexpected_5xx, f"Unexpected 5xx responses: {unexpected_5xx}"
    assert load_ms < 5000
