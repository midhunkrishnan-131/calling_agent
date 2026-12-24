"""Tests for Diya v1 API endpoints and error handling."""

from fastapi.testclient import TestClient

from app.auth.rbac import get_current_user
from app.main import create_app
from app.services.diya_service import get_diya_service
from tests.conftest import make_test_owner


def test_diya_status_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/diya/status")

    assert response.status_code == 200
    assert response.json() == {
        "agent": "diya",
        "status": "development",
        "provider": "mock",
    }


def test_post_test_message_success(client: TestClient) -> None:
    payload = {
        "message": "Hello Diya",
        "session_id": "test-session-001",
    }
    response = client.post("/api/v1/diya/test-message", json=payload)

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "Hello! How can I help you?",
        "session_id": "test-session-001",
        "provider": "mock",
    }


def test_post_test_message_rejects_empty_string(client: TestClient) -> None:
    payload = {
        "message": "",
        "session_id": "test-session-001",
    }
    response = client.post("/api/v1/diya/test-message", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_post_test_message_rejects_whitespace_only(client: TestClient) -> None:
    payload = {
        "message": "   ",
        "session_id": "test-session-001",
    }
    response = client.post("/api/v1/diya/test-message", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_post_test_message_rejects_invalid_json(client: TestClient) -> None:
    response = client.post(
        "/api/v1/diya/test-message",
        content="{invalid-json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_post_test_message_handles_unexpected_service_error() -> None:
    class FailingDiyaService:
        async def handle_test_message(self, message: str, session_id: str):
            raise RuntimeError("Simulated internal failure")

    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_diya_service] = lambda: FailingDiyaService()

    with TestClient(app, raise_server_exceptions=False) as failing_client:
        response = failing_client.post(
            "/api/v1/diya/test-message",
            json={"message": "Hello Diya", "session_id": "test-session-001"},
        )

    assert response.status_code == 500
    body = response.json()
    assert body == {
        "success": False,
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected internal error occurred.",
        },
    }
    assert "Traceback" not in response.text
    assert "Simulated internal failure" not in response.text
