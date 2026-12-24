"""Pydantic schemas for Knowledge Base and RAG endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class DocumentSummarySchema(BaseModel):
    """Public metadata summary for a stored knowledge document (no server paths)."""

    document_id: str
    title: str
    source_name: str
    source_type: str
    category: str
    tags: List[str]
    is_published: bool
    version: int
    file_size_bytes: int
    chunk_count: int = 0
    created_at: datetime
    updated_at: datetime


class DocumentDetailSchema(DocumentSummarySchema):
    """Detailed view of a stored knowledge document including extracted text."""

    content: str
    content_hash: str


class DocumentUploadResponse(BaseModel):
    """Response schema for POST /api/v1/knowledge/documents."""

    success: bool
    document: DocumentSummarySchema


class DocumentListResponse(BaseModel):
    """Response schema for GET /api/v1/knowledge/documents."""

    success: bool
    count: int
    documents: List[DocumentSummarySchema]


class DocumentDetailResponse(BaseModel):
    """Response schema for GET /api/v1/knowledge/documents/{document_id}."""

    success: bool
    document: DocumentDetailSchema


class DocumentDeleteResponse(BaseModel):
    """Response schema for DELETE /api/v1/knowledge/documents/{document_id}."""

    success: bool
    document_id: str
    message: str


class PublishStatusRequest(BaseModel):
    """Request schema for PATCH /api/v1/knowledge/documents/{document_id}/publish."""

    is_published: bool


class FAQCreateRequest(BaseModel):
    """Request schema for POST /api/v1/knowledge/faqs."""

    question: str = Field(..., min_length=3, max_length=1000)
    answer: str = Field(..., min_length=1, max_length=4000)
    category: str = Field(default="general", min_length=1, max_length=64)
    tags: List[str] = Field(default_factory=list)
    is_published: bool = True

    @field_validator("question", "answer", "category")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class FAQSchema(BaseModel):
    """Public representation of a manual FAQ entry."""

    faq_id: str
    question: str
    answer: str
    category: str
    tags: List[str]
    is_published: bool
    version: int
    document_id: str
    created_at: datetime
    updated_at: datetime


class FAQCreateResponse(BaseModel):
    """Response schema for POST /api/v1/knowledge/faqs."""

    success: bool
    faq: FAQSchema


class FAQListResponse(BaseModel):
    """Response schema for GET /api/v1/knowledge/faqs."""

    success: bool
    count: int
    faqs: List[FAQSchema]


class FAQUpdateRequest(BaseModel):
    """Request schema for PATCH /api/v1/knowledge/faqs/{faq_id}."""

    question: Optional[str] = Field(default=None, min_length=3, max_length=1000)
    answer: Optional[str] = Field(default=None, min_length=1, max_length=4000)
    category: Optional[str] = Field(default=None, min_length=1, max_length=64)
    tags: Optional[List[str]] = None
    is_published: Optional[bool] = None

    @field_validator("question", "answer", "category")
    @classmethod
    def optional_not_blank(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty or whitespace only.")
        return cleaned


class FAQDeleteResponse(BaseModel):
    """Response schema for DELETE /api/v1/knowledge/faqs/{faq_id}."""

    success: bool
    faq_id: str
    message: str


class KnowledgeSearchRequest(BaseModel):
    """Request schema for POST /api/v1/knowledge/search."""

    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=20)
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid"
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    published_only: bool = True
    source_type: Optional[str] = None

    @field_validator("query")
    @classmethod
    def query_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query must not be empty or whitespace only.")
        return cleaned


class SearchResultItemSchema(BaseModel):
    """Single ranked retrieval result."""

    chunk_id: str
    document_id: str
    content: str
    score: float
    retrieval_mode: str
    metadata: Dict[str, Any]


class KnowledgeSearchResponse(BaseModel):
    """Response schema for POST /api/v1/knowledge/search."""

    success: bool
    query: str
    mode: str
    count: int
    results: List[SearchResultItemSchema]
