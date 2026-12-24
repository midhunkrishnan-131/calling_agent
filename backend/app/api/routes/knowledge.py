"""Knowledge Base and RAG API v1 routes."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from app.auth.rbac import require_roles

from app.schemas.knowledge import (
    DocumentDeleteResponse,
    DocumentDetailResponse,
    DocumentDetailSchema,
    DocumentListResponse,
    DocumentSummarySchema,
    DocumentUploadResponse,
    FAQCreateRequest,
    FAQCreateResponse,
    FAQDeleteResponse,
    FAQListResponse,
    FAQSchema,
    FAQUpdateRequest,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    PublishStatusRequest,
    SearchResultItemSchema,
)
from app.services.knowledge_service import KnowledgeService, get_knowledge_service

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


def _to_document_summary(
    doc, chunk_count: int
) -> DocumentSummarySchema:
    return DocumentSummarySchema(
        document_id=doc.document_id,
        title=doc.title,
        source_name=doc.source_name,
        source_type=doc.source_type,
        category=doc.category,
        tags=doc.tags,
        is_published=doc.is_published,
        version=doc.version,
        file_size_bytes=doc.file_size_bytes,
        chunk_count=chunk_count,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post(
    "/documents",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    category: str = Form(default="general"),
    tags: str = Form(default=""),
    is_published: bool = Form(default=True),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> DocumentUploadResponse:
    """Upload and ingest a PDF, DOCX, or TXT document."""
    file_bytes = await file.read()
    parsed_tags = [t.strip() for t in tags.split(",") if t.strip()]
    doc, chunk_count = service.ingest_file(
        filename=file.filename or "",
        file_bytes=file_bytes,
        title=title,
        category=category,
        tags=parsed_tags,
        is_published=is_published,
    )
    return DocumentUploadResponse(
        success=True,
        document=_to_document_summary(doc, chunk_count),
    )


@router.get(
    "/documents",
    response_model=DocumentListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_documents(
    service: KnowledgeService = Depends(get_knowledge_service),
) -> DocumentListResponse:
    """List all stored knowledge documents."""
    docs = service.list_documents()
    summaries = [
        _to_document_summary(doc, service.count_document_chunks(doc.document_id))
        for doc in docs
    ]
    return DocumentListResponse(
        success=True,
        count=len(summaries),
        documents=summaries,
    )


@router.get(
    "/documents/{document_id}",
    response_model=DocumentDetailResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_document(
    document_id: str,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> DocumentDetailResponse:
    """Get metadata and extracted content for a specific document."""
    doc = service.get_document(document_id)
    chunk_count = service.count_document_chunks(doc.document_id)
    return DocumentDetailResponse(
        success=True,
        document=DocumentDetailSchema(
            document_id=doc.document_id,
            title=doc.title,
            source_name=doc.source_name,
            source_type=doc.source_type,
            category=doc.category,
            tags=doc.tags,
            is_published=doc.is_published,
            version=doc.version,
            file_size_bytes=doc.file_size_bytes,
            chunk_count=chunk_count,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
            content=doc.content,
            content_hash=doc.content_hash,
        ),
    )


@router.delete(
    "/documents/{document_id}",
    response_model=DocumentDeleteResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def delete_document(
    document_id: str,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> DocumentDeleteResponse:
    """Delete a knowledge document and its indexed chunks."""
    service.delete_document(document_id)
    return DocumentDeleteResponse(
        success=True,
        document_id=document_id,
        message="Document deleted.",
    )


@router.patch(
    "/documents/{document_id}/publish",
    response_model=DocumentUploadResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def toggle_document_publish(
    document_id: str,
    payload: PublishStatusRequest,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> DocumentUploadResponse:
    """Publish or unpublish a knowledge document."""
    doc = service.set_publish_status(document_id, payload.is_published)
    chunk_count = service.count_document_chunks(doc.document_id)
    return DocumentUploadResponse(
        success=True,
        document=_to_document_summary(doc, chunk_count),
    )


@router.post(
    "/faqs",
    response_model=FAQCreateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def create_faq(
    payload: FAQCreateRequest,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> FAQCreateResponse:
    """Create a manual FAQ entry and index it for retrieval."""
    faq = service.create_faq(
        question=payload.question,
        answer=payload.answer,
        category=payload.category,
        tags=payload.tags,
        is_published=payload.is_published,
    )
    return FAQCreateResponse(
        success=True,
        faq=FAQSchema(
            faq_id=faq.faq_id,
            question=faq.question,
            answer=faq.answer,
            category=faq.category,
            tags=faq.tags,
            is_published=faq.is_published,
            version=faq.version,
            document_id=faq.document_id,
            created_at=faq.created_at,
            updated_at=faq.updated_at,
        ),
    )


@router.get(
    "/faqs",
    response_model=FAQListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_faqs(
    service: KnowledgeService = Depends(get_knowledge_service),
) -> FAQListResponse:
    """List all manual FAQ entries."""
    faqs = service.list_faqs()
    return FAQListResponse(
        success=True,
        count=len(faqs),
        faqs=[
            FAQSchema(
                faq_id=f.faq_id,
                question=f.question,
                answer=f.answer,
                category=f.category,
                tags=f.tags,
                is_published=f.is_published,
                version=f.version,
                document_id=f.document_id,
                created_at=f.created_at,
                updated_at=f.updated_at,
            )
            for f in faqs
        ],
    )


@router.patch(
    "/faqs/{faq_id}",
    response_model=FAQCreateResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def update_faq(
    faq_id: str,
    payload: FAQUpdateRequest,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> FAQCreateResponse:
    """Edit or publish/unpublish an existing FAQ."""
    faq = service.update_faq(
        faq_id=faq_id,
        question=payload.question,
        answer=payload.answer,
        category=payload.category,
        tags=payload.tags,
        is_published=payload.is_published,
    )
    return FAQCreateResponse(
        success=True,
        faq=FAQSchema(
            faq_id=faq.faq_id,
            question=faq.question,
            answer=faq.answer,
            category=faq.category,
            tags=faq.tags,
            is_published=faq.is_published,
            version=faq.version,
            document_id=faq.document_id,
            created_at=faq.created_at,
            updated_at=faq.updated_at,
        ),
    )


@router.delete(
    "/faqs/{faq_id}",
    response_model=FAQDeleteResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def delete_faq(
    faq_id: str,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> FAQDeleteResponse:
    """Delete an FAQ and its linked knowledge document."""
    service.delete_faq(faq_id)
    return FAQDeleteResponse(
        success=True,
        faq_id=faq_id,
        message="FAQ deleted.",
    )


@router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeSearchResponse:
    """Search the knowledge base using keyword, semantic, or hybrid retrieval."""
    results = service.search(
        query=payload.query,
        top_k=payload.top_k,
        mode=payload.mode,
        category=payload.category,
        tags=payload.tags,
        published_only=payload.published_only,
        source_type=payload.source_type,
    )
    return KnowledgeSearchResponse(
        success=True,
        query=payload.query,
        mode=payload.mode,
        count=len(results),
        results=[
            SearchResultItemSchema(
                chunk_id=r.chunk_id,
                document_id=r.document_id,
                content=r.content,
                score=r.score,
                retrieval_mode=r.retrieval_mode,
                metadata=r.metadata,
            )
            for r in results
        ],
    )
