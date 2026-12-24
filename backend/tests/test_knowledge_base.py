"""Tests for Knowledge Base ingestion, chunking, retrieval, persistence, and RAG."""

import io
from pathlib import Path

from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.knowledge.chunking import ChunkingService
from app.knowledge.extraction import sanitize_filename
from app.knowledge.models import KnowledgeDocument
from app.main import create_app
from app.repositories.knowledge_store import LocalKnowledgeRepository
from app.services.conversation_service import (
    ConversationService,
    get_conversation_service,
)
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from tests.conftest import make_test_owner


def _build_minimal_pdf_bytes(text: str) -> bytes:
    """Construct a minimal valid PDF containing a single text stream."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        b"4 0 obj << /Length " + str(len(stream)).encode("ascii") + b" >> stream\n"
        + stream
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def _build_minimal_docx_bytes(text: str) -> bytes:
    """Construct a valid DOCX archive in memory using python-docx."""
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_isolated_clients(tmp_path: Path, max_upload_size_bytes: int = 1024 * 1024):
    store_file = tmp_path / "knowledge_store.json"
    settings = Settings(
        knowledge_store_path=str(store_file),
        max_upload_size_bytes=max_upload_size_bytes,
        chunk_size=120,
        chunk_overlap=20,
        retrieval_top_k=3,
        retrieval_min_score=0.1,
    )
    knowledge_svc = KnowledgeService(settings=settings)
    conversation_svc = ConversationService(
        settings=settings,
        knowledge_retriever=knowledge_svc.retriever,
    )
    app = create_app()
    app.dependency_overrides[get_current_user] = make_test_owner
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge_svc
    app.dependency_overrides[get_conversation_service] = lambda: conversation_svc
    return TestClient(app, raise_server_exceptions=False), settings, store_file


def test_pdf_and_docx_extraction_and_listing(tmp_path: Path) -> None:
    client, _, _ = _make_isolated_clients(tmp_path)
    with client:
        pdf_bytes = _build_minimal_pdf_bytes("Diya AI supports 24/7 customer onboarding.")
        pdf_resp = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("onboarding.pdf", pdf_bytes, "application/pdf")},
            data={"title": "Onboarding Guide", "category": "onboarding", "tags": "pdf,guide"},
        )
        assert pdf_resp.status_code == 201
        pdf_doc = pdf_resp.json()["document"]
        assert pdf_doc["source_type"] == "pdf"
        assert pdf_doc["chunk_count"] >= 1

        docx_bytes = _build_minimal_docx_bytes("Refunds are processed within 5 business days.")
        docx_resp = client.post(
            "/api/v1/knowledge/documents",
            files={
                "file": (
                    "refund_policy.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"title": "Refund Policy", "category": "billing"},
        )
        assert docx_resp.status_code == 201
        assert docx_resp.json()["document"]["source_type"] == "docx"

        list_resp = client.get("/api/v1/knowledge/documents")
        assert list_resp.status_code == 200
        assert list_resp.json()["count"] == 2

        detail_resp = client.get(f"/api/v1/knowledge/documents/{pdf_doc['document_id']}")
        assert detail_resp.status_code == 200
        assert "24/7 customer onboarding" in detail_resp.json()["document"]["content"]


def test_invalid_files_and_security_guards(tmp_path: Path) -> None:
    client, _, _ = _make_isolated_clients(tmp_path, max_upload_size_bytes=50)
    with client:
        bad_ext = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400
        assert bad_ext.json()["error"]["code"] == "DOCUMENT_VALIDATION_ERROR"

        spoofed_pdf = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
        )
        assert spoofed_pdf.status_code == 400

        oversized = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("large.txt", b"A" * 100, "text/plain")},
        )
        assert oversized.status_code == 400

    assert sanitize_filename("../../etc/passwd.txt") == "passwd.txt"
    assert sanitize_filename(r"..\..\secret\notes.txt") == "notes.txt"


def test_chunk_generation_with_overlap_and_metadata() -> None:
    doc = KnowledgeDocument(
        document_id="doc-chunk-test",
        title="Chunking Spec",
        source_name="spec.txt",
        source_type="txt",
        content="A" * 130,
        content_hash="hash123",
        file_size_bytes=130,
        category="engineering",
        tags=["rag", "chunking"],
        is_published=True,
        version=2,
    )
    chunker = ChunkingService(chunk_size=50, chunk_overlap=10)
    chunks = chunker.chunk_document(doc)

    assert len(chunks) == 3
    assert chunks[0].metadata["document_id"] == "doc-chunk-test"
    assert chunks[0].metadata["category"] == "engineering"
    assert chunks[0].metadata["version"] == 2
    assert len(chunks[0].content) == 50


def test_duplicate_document_rejected(tmp_path: Path) -> None:
    client, _, _ = _make_isolated_clients(tmp_path)
    with client:
        first = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("company.txt", b"Diya AI is based in Bengaluru.", "text/plain")},
        )
        assert first.status_code == 201

        second = client.post(
            "/api/v1/knowledge/documents",
            files={"file": ("company_copy.txt", b"Diya AI is based in Bengaluru.", "text/plain")},
        )
        assert second.status_code == 409
        assert second.json()["error"]["code"] == "DUPLICATE_DOCUMENT"


def test_faq_creation_and_knowledge_search(tmp_path: Path) -> None:
    client, _, _ = _make_isolated_clients(tmp_path)
    with client:
        faq_resp = client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What are Diya support hours?",
                "answer": "Support is available Monday through Friday from 9 AM to 6 PM IST.",
                "category": "support",
                "tags": ["hours", "support"],
            },
        )
        assert faq_resp.status_code == 201
        assert faq_resp.json()["faq"]["category"] == "support"

        list_faqs = client.get("/api/v1/knowledge/faqs")
        assert list_faqs.status_code == 200
        assert list_faqs.json()["count"] == 1

        for mode in ("keyword", "semantic", "hybrid"):
            search_resp = client.post(
                "/api/v1/knowledge/search",
                json={"query": "support hours", "mode": mode, "category": "support"},
            )
            assert search_resp.status_code == 200
            body = search_resp.json()
            assert body["count"] >= 1
            assert body["results"][0]["retrieval_mode"] == mode
            assert "9 AM to 6 PM IST" in body["results"][0]["content"]


def test_local_persistence_survives_service_restart(tmp_path: Path) -> None:
    store_file = tmp_path / "persistent_store.json"
    settings = Settings(knowledge_store_path=str(store_file))

    svc_before = KnowledgeService(
        settings=settings,
        repository=LocalKnowledgeRepository(store_file),
    )
    svc_before.create_faq(
        question="Where is the office?",
        answer="Our office is in Bengaluru.",
        category="company",
    )

    # Simulate server restart with a fresh KnowledgeService reading the same JSON file
    svc_after = KnowledgeService(
        settings=settings,
        repository=LocalKnowledgeRepository(store_file),
    )
    assert len(svc_after.list_documents()) == 1
    assert len(svc_after.list_faqs()) == 1
    results = svc_after.search("office Bengaluru", mode="hybrid")
    assert len(results) == 1


def test_rag_integration_and_missing_knowledge_fallback(tmp_path: Path) -> None:
    client, _, _ = _make_isolated_clients(tmp_path)
    with client:
        # 1. Missing knowledge -> controlled fallback without inventing company info
        missing_resp = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "rag-1", "message": "What is your enterprise SLA uptime?"},
        )
        assert missing_resp.status_code == 200
        missing_body = missing_resp.json()
        assert missing_body["grounded"] is False
        assert missing_body["sources"] == []
        assert "No verified company knowledge was found" in missing_body["response"]

        # 2. Add FAQ -> grounded response with source attribution
        client.post(
            "/api/v1/knowledge/faqs",
            json={
                "question": "What is your enterprise SLA uptime?",
                "answer": "Our enterprise SLA guarantees 99.9% monthly uptime.",
                "category": "sla",
            },
        )
        grounded_resp = client.post(
            "/api/v1/diya/chat",
            json={"session_id": "rag-1", "message": "What is your enterprise SLA uptime?"},
        )
        assert grounded_resp.status_code == 200
        grounded_body = grounded_resp.json()
        assert grounded_body["grounded"] is True
        assert len(grounded_body["sources"]) >= 1
        assert "99.9% monthly uptime" in grounded_body["response"]
