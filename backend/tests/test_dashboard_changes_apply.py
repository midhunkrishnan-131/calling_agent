"""Changes made in the dashboard must reach every backend path without a restart."""

from fastapi.testclient import TestClient

from app.auth.rbac import get_current_user
from app.main import create_app
from tests.conftest import make_test_owner

_PROMPTS = "/api/v1/diya/prompts"
_HOOKS = "/api/v1/integrations/sarvam/webhooks"
_CSRF = {"X-CSRF-Token": "t"}


def test_uploads_faqs_and_instructions_apply_everywhere() -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    client = TestClient(app)
    client.cookies.set("diya_csrf", "t")

    def on_start(call_id: str) -> dict:
        body = {"interaction_id": call_id, "org_id": "o", "workspace_id": "w", "app_id": "a"}
        response = client.post(f"{_HOOKS}/on-start", json=body)
        assert response.status_code == 200, response.text
        return response.json()["agent_variables"]

    on_start("warm-up")  # build the webhook service before editing
    prompts = client.get(_PROMPTS).json()["prompts"]
    prompts["business_info"] = "Zorbix Traders sells solar lanterns."
    assert client.put(_PROMPTS, json=prompts, headers=_CSRF).status_code == 200
    assert on_start("after-edit")["diya_business_info"] == prompts["business_info"]

    upload = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("warranty.txt", b"The Zorbix lantern warranty lasts 18 months.")},
        data={"title": "Warranty"},
        headers=_CSRF,
    )
    assert upload.status_code == 201, upload.text
    faq = {"question": "What are Zorbix delivery charges?", "answer": "Zorbix delivery charges are 40 rupees."}
    assert client.post("/api/v1/knowledge/faqs", json=faq, headers=_CSRF).status_code == 201

    for question, expected in (
        ("How long does the Zorbix lantern warranty last?", "18 months"),
        ("What are Zorbix delivery charges?", "40 rupees"),
    ):
        tool = client.post(f"{_HOOKS}/tool-query", json={"interaction_id": "call-1", "query": question}).json()
        assert expected in tool["answer_context"], tool
        chat = client.post("/api/v1/diya/chat", json={"session_id": "s1", "message": question}, headers=_CSRF).json()
        assert chat["grounded"] is True
