"""Shared pytest fixtures for Diya backend tests."""

import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

# Ensure backend/ is importable when running pytest from workspace root or backend/
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Tests must never write to the developer's database or error log in data/.
os.environ["SQLITE_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="diya-tests-")) / "diya_test.db")

for _name in ("ORG_ID", "WORKSPACE_ID", "APP_ID", "CAMPAIGN_ID"):
    os.environ[f"SARVAM_{_name}"] = ""
os.environ["SARVAM_OUTBOUND_ENABLED"] = "false"

from app.auth.rbac import get_current_user
from app.main import create_app
from app.repositories.auth_repository import AdminAccount


def make_test_owner() -> AdminAccount:
    now = datetime.now(timezone.utc)
    return AdminAccount(
        account_id="acct-test-owner",
        username="test-owner",
        email="owner@local.test",
        password_hash="not-used",
        role="owner",
        is_active=True,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide an authenticated FastAPI TestClient for legacy functional tests."""
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
