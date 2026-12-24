"""Tests for Admin Dashboard backend endpoints (FAQ CRUD, publish toggle, prompts)."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.prompt_manager import PromptManager
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.main import create_app
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from tests.conftest import make_test_owner


def _isolated_dashboard_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        knowledge_store_path=str(tmp_path / "knowledge_store.json"),
        prompts_store_path=str(tmp_path / "prompts.json"),
    )
    knowledge_svc = KnowledgeService(settings=settings)
    conversation_svc = ConversationService(
        settings=settings,
        prompt_manager=PromptManager(store_path=settings.prompts_store_path),
        knowledge_retriever=knowledge_svc.retriever,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    app.dependency_overrides[get_conversation_service] = lambda: conversation_svc
    return TestClient(app, raise_server_exceptions=False)


def test_document_publish_toggle_and_delete(tmp_path: Path) -> None:
    with _isolated_dashboard_client(tmp_path) as client:
        upload = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("guide.txt", b"Diya Admin Guide content.", "text/plain")},
            data={"is_published": "true"},
        )
        assert upload.status_code == 201
        doc_id = upload.json()["document"]["document_id"]

        unpublish = client.patch(
            f"/api/v1/knowledge/documents/{doc_id}/publish",
            json={"is_published": False},
        )
        assert unpublish.status_code == 200
        assert unpublish.json()["document"]["is_published"] is False
        assert unpublish.json()["document"]["version"] == 2

        delete_resp = client.delete(f"/api/v1/knowledge/documents/{doc_id}")
        assert delete_resp.status_code == 200
        assert delete_resp.json()["success"] is True


def test_faq_crud_lifecycle(tmp_path: Path) -> None:
    with _isolated_dashboard_client(tmp_path) as client:
        create_resp = client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "How do I reset my password?",
                "answer": "Click Forgot Password on the login page.",
                "category": "account",
                "tags": ["auth"],
            },
        )
        assert create_resp.status_code == 201
        faq_id = create_resp.json()["faq"]["faq_id"]

        edit_resp = client.patch(
            f"/api/v1/knowledge/faqs/{faq_id}",
            json={
                "answer": "Use the Reset Password link under Account Settings.",
                "is_published": False,
            },
        )
        assert edit_resp.status_code == 200
        assert edit_resp.json()["faq"]["is_published"] is False
        assert edit_resp.json()["faq"]["version"] == 2
        assert "Account Settings" in edit_resp.json()["faq"]["answer"]

        del_resp = client.delete(f"/api/v1/knowledge/faqs/{faq_id}")
        assert del_resp.status_code == 200
        assert client.get("/api/v1/knowledge/faqs").json()["count"] == 0


def test_prompt_get_preview_and_save(tmp_path: Path) -> None:
    with _isolated_dashboard_client(tmp_path) as client:
        get_resp = client.get("/api/v1/diya/prompts")
        assert get_resp.status_code == 200
        prompts = get_resp.json()["prompts"]
        assert "identity" in prompts

        updated_payload = {
            **prompts,
            "business_info": "Diya supports Acme Corp customer inquiries.",
            "response_tone": "Crisp, friendly, and concise.",
        }

        preview_resp = client.post("/api/v1/diya/prompts/preview", json=updated_payload)
        assert preview_resp.status_code == 200
        assert "Acme Corp" in preview_resp.json()["preview"]

        save_resp = client.put("/api/v1/diya/prompts", json=updated_payload)
        assert save_resp.status_code == 200
        assert "Acme Corp" in save_resp.json()["prompts"]["business_info"]

        # Verify persisted
        reloaded = client.get("/api/v1/diya/prompts")
        assert "Acme Corp" in reloaded.json()["prompts"]["business_info"]


def test_dashboard_static_assets_served(tmp_path: Path) -> None:
    with _isolated_dashboard_client(tmp_path) as client:
        root_resp = client.get("/", follow_redirects=False)
        assert root_resp.status_code in (302, 307)
        assert root_resp.headers["location"] == "/dashboard/"

        html_resp = client.get("/dashboard/")
        assert html_resp.status_code == 200
        assert "Diya AI 2.0" in html_resp.text

        for asset in ("/dashboard/css/styles.css", "/dashboard/js/api.js", "/dashboard/js/app.js"):
            asset_resp = client.get(asset)
            assert asset_resp.status_code == 200
