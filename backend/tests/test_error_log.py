"""Error log capture, persistence and access control for the Error Logs page."""

import logging
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.auth.rbac import get_current_user
from app.core.error_log import ErrorLogStore, get_error_log_store
from app.main import create_app
from app.repositories.auth_repository import AdminAccount
from tests.conftest import make_test_owner

_CSRF = {"X-CSRF-Token": "t"}


def _client(role: str = "owner") -> TestClient:
    app = create_app()
    now = datetime.now(timezone.utc)
    user = make_test_owner() if role == "owner" else AdminAccount(
        account_id=role, username=role, email=f"{role}@local.test", password_hash="x",
        role=role, is_active=True, created_at=now, updated_at=now,
    )
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def test_failed_requests_server_logs_and_crashes_are_recorded() -> None:
    get_error_log_store().clear()
    client = _client()

    @client.app.get("/boom-for-test")
    def boom() -> None:
        raise RuntimeError("boom password=Hunter2")

    missing = client.get("/no-such-page?token=abc")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Not Found"}  # body still reaches the client
    assert client.get("/boom-for-test").status_code == 500
    logging.getLogger("diya.sample").error("background job failed")

    errors = client.get("/api/v1/monitoring/errors").json()["errors"]
    by_source = {(e["source"], e["path"]): e for e in errors}
    assert by_source[("request", "/no-such-page")]["status"] == 404
    crash = by_source[("request", "/boom-for-test")]
    assert "RuntimeError" in crash["message"] and "Traceback" in crash["detail"]
    assert "Hunter2" not in str(errors) and "token=abc" not in str(errors)
    assert any(e["source"] == "server" and e["message"] == "background job failed" for e in errors)
    assert len([e for e in errors if e["path"] == "/boom-for-test"]) == 1


def test_browser_reports_and_role_restrictions() -> None:
    get_error_log_store().clear()
    viewer = _client("viewer")
    viewer.cookies.set("diya_csrf", "t")
    report = {"code": "JS_ERROR", "message": "x is undefined", "page": "page-voice"}
    assert viewer.post("/api/v1/monitoring/client-errors", json=report, headers=_CSRF).status_code == 200
    assert viewer.get("/api/v1/monitoring/errors").status_code == 403

    admin = _client("admin")
    assert admin.delete("/api/v1/monitoring/errors").status_code == 403
    found = admin.get("/api/v1/monitoring/errors?source=browser").json()["errors"]
    assert [e["message"] for e in found] == ["x is undefined"]

    owner = _client()
    assert owner.delete("/api/v1/monitoring/errors").json()["removed"] >= 1
    assert owner.get("/api/v1/monitoring/errors").json()["errors"] == []


def test_store_survives_restart_and_stays_bounded(tmp_path: Path) -> None:
    path = tmp_path / "errors.jsonl"
    store = ErrorLogStore(path, max_entries=5)
    for number in range(23):
        store.add(source="server", level="error", message=f"m{number}")
    assert len(path.read_text(encoding="utf-8").splitlines()) <= 10
    assert [e["message"] for e in ErrorLogStore(path, max_entries=5).list()] == ["m22", "m21", "m20", "m19", "m18"]
