"""Tests for AI Evaluation, Quality Monitoring, Regression, and Unanswered Tracking."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.prompt_manager import PromptManager
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.main import create_app
from app.repositories.evaluation_store import LocalEvaluationRepository
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from app.services.evaluation_service import EvaluationService, get_evaluation_service
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from tests.conftest import make_test_owner


def _isolated_eval_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        knowledge_store_path=str(tmp_path / "knowledge_store.json"),
        prompts_store_path=str(tmp_path / "prompts.json"),
        evaluation_store_path=str(tmp_path / "evaluation_store.json"),
    )
    knowledge_svc = KnowledgeService(settings=settings)
    prompt_mgr = PromptManager(store_path=settings.prompts_store_path)
    eval_svc = EvaluationService(
        settings=settings,
        repository=LocalEvaluationRepository(settings.evaluation_store_path),
        knowledge_service=knowledge_svc,
        prompt_manager=prompt_mgr,
    )
    conv_svc = ConversationService(
        settings=settings,
        prompt_manager=prompt_mgr,
        knowledge_retriever=knowledge_svc.retriever,
        evaluation_service=eval_svc,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    app.dependency_overrides[get_evaluation_service] = lambda: eval_svc
    app.dependency_overrides[get_conversation_service] = lambda: conv_svc
    return TestClient(app, raise_server_exceptions=False)


def test_default_dataset_and_test_cases_listing(tmp_path: Path) -> None:
    with _isolated_eval_client(tmp_path) as client:
        ds_resp = client.get("/api/v1/evaluation/datasets")
        assert ds_resp.status_code == 200
        assert ds_resp.json()["count"] == 1
        assert ds_resp.json()["datasets"][0]["test_case_count"] == 7

        tc_resp = client.get("/api/v1/evaluation/test-cases?category=missing_info")
        assert tc_resp.status_code == 200
        assert tc_resp.json()["count"] == 1
        assert tc_resp.json()["test_cases"][0]["category"] == "missing_info"


def test_evaluation_run_and_regression_comparison(tmp_path: Path) -> None:
    with _isolated_eval_client(tmp_path) as client:
        # Baseline run: no company knowledge yet -> RAG cases fail, fallback cases pass
        baseline = client.post(
            "/api/v1/evaluation/runs",
            json={"dataset_id": "default-diya-eval-v1"},
        )
        assert baseline.status_code == 201
        base_run = baseline.json()["run"]
        assert base_run["summary"]["total_cases"] == 7
        assert base_run["summary"]["failed_cases"] >= 1

        # Add fictional Veloce Cloud Labs knowledge
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What are Veloce Cloud Labs support hours?",
                "answer": "Veloce Cloud Labs support operates 9 AM to 6 PM IST.",
                "category": "support",
            },
        )
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "Where is Veloce Cloud Labs headquartered?",
                "answer": "Veloce Cloud Labs is headquartered in Bengaluru.",
                "category": "company",
            },
        )
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What is the uptime guarantee on the Enterprise SLA?",
                "answer": "Veloce Enterprise SLA guarantees 99.9% monthly uptime.",
                "category": "sla",
            },
        )

        candidate = client.post(
            "/api/v1/evaluation/runs",
            json={"dataset_id": "default-diya-eval-v1"},
        )
        assert candidate.status_code == 201
        cand_run = candidate.json()["run"]
        assert cand_run["summary"]["passed_cases"] > base_run["summary"]["passed_cases"]

        compare = client.post(
            "/api/v1/evaluation/runs/compare",
            json={
                "baseline_run_id": base_run["run_id"],
                "candidate_run_id": cand_run["run_id"],
            },
        )
        assert compare.status_code == 200
        comp_body = compare.json()
        assert comp_body["pass_rate_delta"] > 0
        assert len(comp_body["improvements"]) >= 1
        assert comp_body["regressions"] == []


def test_unanswered_question_tracking_and_faq_conversion(tmp_path: Path) -> None:
    with _isolated_eval_client(tmp_path) as client:
        # Ask an ungrounded question -> automatically recorded as unanswered
        chat_resp = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "uq-sess-1", "message": "Does Veloce offer student discounts?"},
        )
        assert chat_resp.status_code == 200
        assert chat_resp.json()["grounded"] is False

        uq_list = client.get("/api/v1/evaluation/unanswered")
        assert uq_list.status_code == 200
        assert uq_list.json()["count"] == 1
        q_item = uq_list.json()["questions"][0]
        assert q_item["status"] == "open"

        # Convert to FAQ
        conv = client.post(
            f"/api/v1/evaluation/unanswered/{q_item['question_id']}/convert-to-faq",
            json={
                "answer": "Yes, Veloce offers a 20% discount for verified students.",
                "category": "pricing",
            },
        )
        assert conv.status_code == 200
        assert conv.json()["faq_id"].startswith("faq-")

        # Verify subsequent chat uses the newly converted FAQ
        grounded_chat = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "uq-sess-2", "message": "Does Veloce offer student discounts?"},
        )
        assert grounded_chat.status_code == 200
        assert grounded_chat.json()["grounded"] is True
        assert "20% discount" in grounded_chat.json()["response"]


def test_custom_dataset_creation_and_error_handling(tmp_path: Path) -> None:
    with _isolated_eval_client(tmp_path) as client:
        ds = client.post(
            "/api/v1/evaluation/datasets",
            json={
                "name": "Custom Smoke Set",
                "description": "Small custom dataset",
                "test_cases": [
                    {
                        "test_id": "smoke-1",
                        "user_question": "What is your refund policy?",
                        "expected_behavior": "Fallback cleanly when missing.",
                        "relevant_source": "none",
                        "category": "missing_info",
                        "expected_keywords": ["no verified company knowledge"],
                        "expect_grounded": False,
                    }
                ],
            },
        )
        assert ds.status_code == 201
        ds_id = ds.json()["dataset"]["dataset_id"]

        run = client.post("/api/v1/evaluation/runs", json={"dataset_id": ds_id})
        assert run.status_code == 201
        assert run.json()["run"]["summary"]["passed_cases"] == 1

        missing_run = client.get("/api/v1/evaluation/runs/non-existent-run")
        assert missing_run.status_code == 404
        assert missing_run.json()["error"]["code"] == "EVALUATION_NOT_FOUND"

        html = client.get("/dashboard/").text
        assert "Quality &amp; Evaluation" in html
