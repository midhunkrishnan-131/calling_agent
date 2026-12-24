"""Comprehensive tests for Stage 2 Local Admin Authentication, RBAC, CSRF, and Audit Logs."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.auth.rbac import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from app.auth.security import hash_password, hash_session_token, verify_password
from app.core.config import Settings
from app.main import create_app
from app.repositories.auth_repository import SQLiteAuthRepository
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import SQLiteKnowledgeRepository
from app.services.auth_service import AuthService, get_auth_service
from app.services.knowledge_service import KnowledgeService, get_knowledge_service


def _isolated_auth_app(tmp_path: Path, session_ttl: int = 3600, max_attempts: int = 3):
    db_path = tmp_path / "auth_test.db"
    settings = Settings(
        sqlite_db_path=str(db_path),
        session_ttl_seconds=session_ttl,
        login_max_attempts=max_attempts,
        login_lockout_seconds=300,
        local_owner_bootstrap_username="owner1",
        local_owner_bootstrap_email="owner1@local.dev",
        local_owner_bootstrap_password="OwnerStrongPass!123",
    )
    db = SQLiteDatabase(db_path)
    auth_svc = AuthService(settings=settings, repository=SQLiteAuthRepository(db))
    knowledge_svc = KnowledgeService(
        settings=settings, repository=SQLiteKnowledgeRepository(db)
    )
    app = create_app()
    app.dependency_overrides[get_auth_service] = lambda: auth_svc
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    return app, auth_svc, db_path, settings


def test_argon2id_password_hashing_and_verification() -> None:
    hashed = hash_password("MySecurePass!99")
    assert hashed.startswith("$argon2id$")
    assert verify_password("MySecurePass!99", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_unauthenticated_access_fails_closed(tmp_path: Path) -> None:
    app, _, _, _ = _isolated_auth_app(tmp_path)
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/diya/status").status_code == 401
        assert client.get("/api/v1/knowledge/documents").status_code == 401
        assert client.get("/api/v1/evaluation/runs").status_code == 401
        assert client.post("/api/v1/diya/chat", json={"session_id": "s", "message": "hi"}).status_code == 401


def test_login_hashed_session_csrf_and_logout_lifecycle(tmp_path: Path) -> None:
    app, auth_svc, db_path, _ = _isolated_auth_app(tmp_path)
    with TestClient(app, raise_server_exceptions=False) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "OwnerStrongPass!123"},
        )
        assert login.status_code == 200
        body = login.json()
        assert body["user"]["role"] == "owner"
        csrf = body["csrf_token"]

        raw_cookie = client.cookies.get(SESSION_COOKIE_NAME)
        assert raw_cookie is not None
        # Verify ONLY hashed token is stored in SQLite (not raw cookie)
        db = SQLiteDatabase(db_path)
        with db.connection() as conn:
            row = conn.execute("SELECT token_hash FROM admin_sessions").fetchone()
        assert row is not None
        assert row["token_hash"] != raw_cookie
        assert row["token_hash"] == hash_session_token(raw_cookie)

        # Authenticated GET succeeds
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["account"]["username"] == "owner1"

        # State-changing POST without CSRF header fails (403)
        no_csrf = client.post(
            "/api/v1/knowledge/faqs",
            json={"question": "Test Q?", "answer": "Test A."},
        )
        assert no_csrf.status_code == 403
        assert no_csrf.json()["error"]["code"] == "AUTHORIZATION_ERROR"

        # Logout with CSRF succeeds and revokes session
        logout = client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": csrf},
        )
        assert logout.status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 401


def test_rbac_owner_admin_viewer_permissions_and_audit_logs(tmp_path: Path) -> None:
    app, _, _, _ = _isolated_auth_app(tmp_path)
    with TestClient(app, raise_server_exceptions=False) as owner_client:
        login = owner_client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "OwnerStrongPass!123"},
        )
        owner_csrf = login.json()["csrf_token"]

        # Owner creates Admin and Viewer accounts
        r_admin = owner_client.post(
            "/api/v1/auth/accounts",
            json={
                "username": "admin1",
                "email": "admin1@local.dev",
                "password": "AdminPass!123",
                "role": "admin",
            },
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert r_admin.status_code == 201

        r_viewer = owner_client.post(
            "/api/v1/auth/accounts",
            json={
                "username": "viewer1",
                "email": "viewer1@local.dev",
                "password": "ViewerPass!123",
                "role": "viewer",
            },
            headers={"X-CSRF-Token": owner_csrf},
        )
        assert r_viewer.status_code == 201

    # Admin can write FAQs, cannot read audit logs
    with TestClient(app, raise_server_exceptions=False) as admin_client:
        a_login = admin_client.post(
            "/api/v1/auth/login",
            json={"username": "admin1", "password": "AdminPass!123"},
        )
        a_csrf = a_login.json()["csrf_token"]
        assert admin_client.get("/api/v1/knowledge/faqs").status_code == 200
        assert admin_client.get("/api/v1/auth/audit-logs").status_code == 403
        assert (
            admin_client.post(
                "/api/v1/knowledge/faqs",
                json={"question": "Admin FAQ?", "answer": "Yes."},
                headers={"X-CSRF-Token": a_csrf},
            ).status_code
            == 201
        )

    # Viewer can read, cannot write FAQs or view audit logs
    with TestClient(app, raise_server_exceptions=False) as viewer_client:
        v_login = viewer_client.post(
            "/api/v1/auth/login",
            json={"username": "viewer1", "password": "ViewerPass!123"},
        )
        v_csrf = v_login.json()["csrf_token"]
        assert viewer_client.get("/api/v1/knowledge/faqs").status_code == 200
        assert viewer_client.get("/api/v1/auth/audit-logs").status_code == 403
        assert (
            viewer_client.post(
                "/api/v1/knowledge/faqs",
                json={"question": "Viewer FAQ?", "answer": "Blocked."},
                headers={"X-CSRF-Token": v_csrf},
            ).status_code
            == 403
        )

    # Owner inspects audit logs and sees denied events
    with TestClient(app, raise_server_exceptions=False) as owner_client:
        owner_client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "OwnerStrongPass!123"},
        )
        logs = owner_client.get("/api/v1/auth/audit-logs")
        assert logs.status_code == 200
        actions = [entry["action"] for entry in logs.json()["logs"]]
        assert "LOGIN" in actions
        assert "ACCOUNT_CREATE" in actions
        assert "AUTHZ_DENIED" in actions


def test_brute_force_rate_limit_and_session_expiration(tmp_path: Path) -> None:
    app, auth_svc, _, _ = _isolated_auth_app(tmp_path, max_attempts=3)
    with TestClient(app, raise_server_exceptions=False) as client:
        for _ in range(3):
            bad = client.post(
                "/api/v1/auth/login",
                json={"username": "owner1", "password": "WrongPassword!"},
            )
            assert bad.status_code == 401

        locked = client.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "OwnerStrongPass!123"},
        )
        assert locked.status_code == 429
        assert locked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    # Expired session is rejected
    raw_tok = "expired-test-token"
    acct = auth_svc.repository.get_account_by_username("owner1")
    assert acct is not None
    auth_svc.repository.create_session(
        token_hash=hash_session_token(raw_tok),
        account_id=acct.account_id,
        username=acct.username,
        role=acct.role,
        expires_at=datetime.now(timezone.utc) - timedelta(seconds=10),
    )
    with TestClient(app, raise_server_exceptions=False) as exp_client:
        exp_client.cookies.set(SESSION_COOKIE_NAME, raw_tok)
        assert exp_client.get("/api/v1/auth/me").status_code == 401


def test_session_persists_across_backend_restart(tmp_path: Path) -> None:
    app1, _, db_path, settings = _isolated_auth_app(tmp_path)
    with TestClient(app1, raise_server_exceptions=False) as client1:
        login = client1.post(
            "/api/v1/auth/login",
            json={"username": "owner1", "password": "OwnerStrongPass!123"},
        )
        assert login.status_code == 200
        cookie_val = client1.cookies.get(SESSION_COOKIE_NAME)
        assert cookie_val is not None

    # Simulate backend restart with fresh AuthService reading same SQLite file
    fresh_auth_svc = AuthService(
        settings=settings,
        repository=SQLiteAuthRepository(SQLiteDatabase(db_path)),
    )
    app2 = create_app()
    app2.dependency_overrides[get_auth_service] = lambda: fresh_auth_svc
    with TestClient(app2, raise_server_exceptions=False) as client2:
        client2.cookies.set(SESSION_COOKIE_NAME, cookie_val)
        me = client2.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["account"]["username"] == "owner1"
