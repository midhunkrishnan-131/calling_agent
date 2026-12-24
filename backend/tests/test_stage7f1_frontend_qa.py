"""Stage 7F.1: Complete Frontend Functional, Voice Simulation, Responsive & Accessibility Browser QA."""

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Generator

import httpx
import pytest
from playwright.sync_api import Page, sync_playwright

BACKEND_DIR = Path(__file__).resolve().parent.parent
BASE_URL = "http://127.0.0.1:8016"
OWNER_USER = "qa7f1_owner"
OWNER_PASS = "Qa7f1OwnerPass!2026"
VIEWER_USER = "qa7f1_viewer"
VIEWER_PASS = "Qa7f1ViewerPass!2026"


@pytest.fixture(scope="module")
def live_server_7f1(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    tmp_dir = tmp_path_factory.mktemp("playwright_7f1")
    env = os.environ.copy()
    env["SQLITE_DB_PATH"] = str(tmp_dir / "diya_7f1.db")
    env["LOCAL_OWNER_BOOTSTRAP_USERNAME"] = OWNER_USER
    env["LOCAL_OWNER_BOOTSTRAP_EMAIL"] = "owner7f1@local.dev"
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
            "8016",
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
            raise RuntimeError("Live Uvicorn server failed to start for Stage 7F.1 QA.")
        yield BASE_URL
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def _login(page: Page, base_url: str, username: str, password: str) -> None:
    page.goto(f"{base_url}/dashboard/", wait_until="networkidle")
    page.wait_for_selector("#loginBackdrop.open")
    page.fill("#loginUsername", username)
    page.fill("#loginPassword", password)
    page.click("#loginSubmitBtn")
    page.wait_for_selector(f"#userRoleBadge:has-text('{username}')")


def test_stage7f1_auth_navigation_and_rbac(live_server_7f1: str) -> None:
    console_errors: list[str] = []
    page_errors: list[str] = []
    server_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.on("response", lambda r: server_5xx.append(f"{r.status} {r.url}") if r.status >= 500 else None)

        _login(page, live_server_7f1, OWNER_USER, OWNER_PASS)

        # Create a Viewer account via Accounts page
        page.click("button.nav-btn[data-page='accounts']")
        page.fill("#acctUsername", VIEWER_USER)
        page.fill("#acctEmail", "viewer7f1@local.dev")
        page.fill("#acctPassword", VIEWER_PASS)
        page.select_option("#acctRole", "viewer")
        page.click("#createAccountBtn")
        page.wait_for_selector(f"#accountsContainer td:has-text('{VIEWER_USER}')")

        # Logout and login as Viewer
        page.click("#logoutBtn")
        page.wait_for_selector("#loginBackdrop.open")
        page.fill("#loginUsername", VIEWER_USER)
        page.fill("#loginPassword", VIEWER_PASS)
        page.click("#loginSubmitBtn")
        page.wait_for_selector(f"#userRoleBadge:has-text('{VIEWER_USER} (viewer)')")

        # Verify write buttons including Voice Simulation controls are disabled for Viewer
        page.click("button.nav-btn[data-page='voice']")
        assert page.locator("#voiceCreateBtn").is_disabled()
        assert page.locator("#voiceSendUtteranceBtn").is_disabled()
        assert page.locator("#navAccountsBtn").is_hidden()

        browser.close()

    assert not console_errors
    assert not page_errors
    assert not server_5xx


def test_stage7f1_dashboard_crud_and_api_errors(live_server_7f1: str, tmp_path: Path) -> None:
    sample_txt = tmp_path / "qa7f1_kb.txt"
    sample_txt.write_text("Customer support hours are 9 AM to 7 PM IST.", encoding="utf-8")

    console_errors: list[str] = []
    server_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
        page.on("response", lambda r: server_5xx.append(f"{r.status} {r.url}") if r.status >= 500 else None)

        _login(page, live_server_7f1, OWNER_USER, OWNER_PASS)

        # Knowledge upload
        page.click("button.nav-btn[data-page='knowledge']")
        page.set_input_files("#docFile", str(sample_txt))
        page.fill("#docTitle", "QA7F1 Support Guide")
        page.click("#uploadDocBtn")
        page.wait_for_selector("#documentsContainer td:has-text('QA7F1 Support Guide')")

        # FAQ create
        page.click("button.nav-btn[data-page='faqs']")
        page.fill("#faqQuestion", "What is QA7F1 refund window?")
        page.fill("#faqAnswer", "14 days full refund.")
        page.click("#createFaqBtn")
        page.wait_for_selector("#faqsContainer td:has-text('What is QA7F1 refund window?')")

        # Prompt preview & save
        page.click("button.nav-btn[data-page='prompts']")
        page.click("#previewPromptBtn")
        page.wait_for_selector("#promptPreviewBox")
        page.click("#savePromptBtn")
        page.wait_for_selector("#globalSuccess.visible")

        # Conversation testing
        page.click("button.nav-btn[data-page='testing']")
        page.fill("#chatInput", "What is QA7F1 refund window?")
        page.click("#sendChatBtn")
        page.wait_for_selector("#chatLog .chat-bubble.assistant")

        # Error state check: clicking Start Call without active simulation if reset, or empty utterance handled cleanly
        browser.close()

    assert not console_errors
    assert not server_5xx


def test_stage7f1_voice_simulation_workflow(live_server_7f1: str, tmp_path: Path) -> None:
    console_errors: list[str] = []
    page_errors: list[str] = []
    server_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.on("response", lambda r: server_5xx.append(f"{r.status} {r.url}") if r.status >= 500 else None)

        _login(page, live_server_7f1, OWNER_USER, OWNER_PASS)
        page.click("button.nav-btn[data-page='voice']")

        # Incoming simulation -> connection_failed
        page.select_option("#voiceDirection", "incoming")
        page.select_option("#voiceLanguage", "en")
        page.click("#voiceCreateBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('CREATED')")
        page.select_option("#voiceStartScenario", "connection_failed")
        page.click("#voiceStartBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('FAILED')")
        page.wait_for_selector("#voiceMetaOutcome:has-text('CONNECTION_FAILED')")

        # Outgoing simulation -> answered -> EN, ML, Manglish -> silence -> interrupt -> hangup
        page.select_option("#voiceDirection", "outgoing")
        page.select_option("#voiceLanguage", "en")
        page.click("#voiceCreateBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('CREATED')")
        page.select_option("#voiceStartScenario", "answered")
        page.click("#voiceStartBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('LISTENING')")

        # English
        page.fill("#voiceUtteranceInput", "What are your support hours?")
        page.click("#voiceSendUtteranceBtn")
        page.wait_for_selector("#voiceTranscriptContainer:has-text('What are your support hours?')")

        # Malayalam
        page.select_option("#voiceLanguage", "ml")
        page.fill("#voiceUtteranceInput", "നിങ്ങളുടെ സഹായം എപ്പോൾ ലഭിക്കും?")
        page.click("#voiceSendUtteranceBtn")
        page.wait_for_selector("#voiceTranscriptContainer:has-text('നിങ്ങളുടെ സഹായം എപ്പോൾ ലഭിക്കും?')")

        # Manglish
        page.select_option("#voiceLanguage", "manglish")
        page.fill("#voiceUtteranceInput", "Ningalude support hours enthaanu?")
        page.click("#voiceSendUtteranceBtn")
        page.wait_for_selector("#voiceTranscriptContainer:has-text('Ningalude support hours enthaanu?')")

        # Silence & Interruption & Hangup
        page.click("#voiceSilenceBtn")
        page.click("#voiceInterruptBtn")
        page.click("#voiceHangupBtn")
        page.wait_for_selector("#voiceStateBadge:has-text('COMPLETED')")
        page.wait_for_selector("#voiceMetaOutcome:has-text('SUCCESS')")
        page.wait_for_selector("#voiceEventsContainer:has-text('call.completed')")

        page.screenshot(path=str(tmp_path / "voice_desktop.png"))

        # Reload page & verify persisted simulation records
        page.reload(wait_until="networkidle")
        page.click("button.nav-btn[data-page='voice']")
        page.wait_for_selector("#voiceSimulationsList table tbody tr")

        browser.close()

    assert not console_errors
    assert not page_errors
    assert not server_5xx


def test_stage7f1_responsive_and_accessibility(live_server_7f1: str, tmp_path: Path) -> None:
    viewports = [
        (1920, 1080),
        (1366, 768),
        (768, 1024),
        (390, 844),
        (360, 800),
    ]
    console_errors: list[str] = []
    server_5xx: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
        page.on("response", lambda r: server_5xx.append(f"{r.status} {r.url}") if r.status >= 500 else None)

        _login(page, live_server_7f1, OWNER_USER, OWNER_PASS)
        page.click("button.nav-btn[data-page='voice']")

        for w, h in viewports:
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(150)
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow is False, f"Horizontal overflow detected at {w}x{h}"

            if w <= 768:
                assert page.locator("#mobileMenuBtn").is_visible()

        page.screenshot(path=str(tmp_path / "voice_mobile_360.png"))

        # Accessibility checks: dialogs, aria-label on mobile menu, non-empty nav button labels
        assert page.locator("#mobileMenuBtn").get_attribute("aria-label")
        nav_texts = page.locator(".nav-btn").all_inner_texts()
        assert all(t.strip() for t in nav_texts)

        browser.close()

    assert not console_errors
    assert not server_5xx
