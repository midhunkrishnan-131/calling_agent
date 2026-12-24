"""Domain models for Knowledge Base documents, chunks, FAQs, and retrieval."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List


@dataclass
class DocumentVersion:
    """Version snapshot metadata for a knowledge document."""

    version: int
    content_hash: str
    updated_at: datetime
    note: str = ""


@dataclass
class KnowledgeDocument:
    """Stored knowledge document (uploaded file or manual entry)."""

    document_id: str
    title: str
    source_name: str
    source_type: str  # "pdf", "docx", "txt", "faq"
    content: str
    content_hash: str
    file_size_bytes: int
    category: str = "general"
    tags: List[str] = field(default_factory=list)
    is_published: bool = True
    version: int = 1
    version_history: List[DocumentVersion] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class KnowledgeChunk:
    """Chunked text segment with embedding vector and preserved metadata."""

    chunk_id: str
    document_id: str
    chunk_index: int
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: List[float] = field(default_factory=list)


@dataclass
class FAQEntry:
    """Manual FAQ item."""

    faq_id: str
    question: str
    answer: str
    category: str = "general"
    tags: List[str] = field(default_factory=list)
    is_published: bool = True
    version: int = 1
    document_id: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class RetrievedChunk:
    """Ranked retrieval result with similarity score and source attribution."""

    chunk_id: str
    document_id: str
    content: str
    score: float
    retrieval_mode: str
    metadata: Dict[str, Any] = field(default_factory=dict)
