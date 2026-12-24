"""Knowledge management service handling ingestion, versioning, FAQs, and search."""

import uuid
from datetime import datetime, timezone
from functools import lru_cache
from typing import List, Optional

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.knowledge.chunking import ChunkingService
from app.knowledge.embeddings import (
    EmbeddingProvider,
    FallbackEmbeddingProvider,
    HashingEmbeddingProvider,
    NeuralEmbeddingProvider,
)
from app.knowledge.reranker import CrossEncoderReranker, SafeFallbackReranker
from app.knowledge.extraction import (
    clean_text,
    compute_content_hash,
    extract_text_from_bytes,
    validate_file_bytes,
)
from app.knowledge.models import (
    DocumentVersion,
    FAQEntry,
    KnowledgeChunk,
    KnowledgeDocument,
    RetrievedChunk,
)
from app.knowledge.retriever import KnowledgeRetriever, RetrievalMode
from app.repositories.knowledge_store import (
    KnowledgeRepository,
    LocalKnowledgeRepository,
)

logger = get_logger("diya.knowledge")


class DuplicateDocumentError(Exception):
    """Raised when an identical document already exists in the knowledge base."""


class KnowledgeNotFoundError(Exception):
    """Raised when a requested knowledge document or FAQ is not found."""


class KnowledgeService:
    """Service layer for document ingestion, FAQ management, versioning, and RAG retrieval."""

    def __init__(
        self,
        settings: Settings | None = None,
        repository: KnowledgeRepository | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.repository = repository or LocalKnowledgeRepository(
            self.settings.knowledge_store_path
        )
        self.embedding_provider = embedding_provider or self._build_embedding_provider()
        self.chunking_service = ChunkingService(
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
        )
        self.retriever = KnowledgeRetriever(
            repository=self.repository,
            embedding_provider=self.embedding_provider,
            reranker=self._build_reranker(),
        )

    def _build_reranker(self):
        if not self.settings.reranker_enabled:
            return None
        primary = CrossEncoderReranker(
            model_name=self.settings.reranker_model_name,
            device=self.settings.embedding_device,
            allow_download=self.settings.reranker_allow_download,
        )
        return SafeFallbackReranker(primary=primary)

    def _build_embedding_provider(self) -> EmbeddingProvider:
        mode = self.settings.embedding_provider.strip().lower()
        if mode in {"neural", "auto"}:
            neural = NeuralEmbeddingProvider(
                model_name=self.settings.embedding_model_name,
                batch_size=self.settings.embedding_batch_size,
                device=self.settings.embedding_device,
                allow_download=self.settings.embedding_allow_download,
            )
            if mode == "auto":
                return FallbackEmbeddingProvider(primary=neural)
            return neural
        return HashingEmbeddingProvider()

    def _build_chunks_with_embeddings(
        self, document: KnowledgeDocument
    ) -> List[KnowledgeChunk]:
        chunks = self.chunking_service.chunk_document(document)
        if not chunks:
            return chunks
        vectors = self.embedding_provider.embed_batch([c.content for c in chunks])
        for chunk, vec in zip(chunks, vectors):
            chunk.embedding = vec
            chunk.metadata["embedding_model"] = self.embedding_provider.model_id
            chunk.metadata["embedding_dimensions"] = self.embedding_provider.dimensions
        return chunks

    def ingest_file(
        self,
        filename: str,
        file_bytes: bytes,
        title: Optional[str] = None,
        category: str = "general",
        tags: Optional[List[str]] = None,
        is_published: bool = True,
    ) -> tuple[KnowledgeDocument, int]:
        """Validate, extract, deduplicate, chunk, and store an uploaded document."""
        safe_name, file_type = validate_file_bytes(
            filename=filename,
            file_bytes=file_bytes,
            max_size_bytes=self.settings.max_upload_size_bytes,
        )
        cleaned_text = extract_text_from_bytes(file_type=file_type, file_bytes=file_bytes)
        content_hash = compute_content_hash(cleaned_text)

        existing = self.repository.find_document_by_hash(content_hash)
        if existing is not None:
            raise DuplicateDocumentError(
                f"Duplicate document detected (matches existing document '{existing.document_id}')."
            )

        now = datetime.now(timezone.utc)
        doc_id = f"doc-{uuid.uuid4().hex[:12]}"
        doc_title = (title or safe_name).strip()
        cleaned_tags = [t.strip() for t in (tags or []) if t.strip()]

        document = KnowledgeDocument(
            document_id=doc_id,
            title=doc_title,
            source_name=safe_name,
            source_type=file_type,
            content=cleaned_text,
            content_hash=content_hash,
            file_size_bytes=len(file_bytes),
            category=category.strip() or "general",
            tags=cleaned_tags,
            is_published=is_published,
            version=1,
            version_history=[
                DocumentVersion(
                    version=1,
                    content_hash=content_hash,
                    updated_at=now,
                    note="Initial ingestion",
                )
            ],
            created_at=now,
            updated_at=now,
        )
        chunks = self._build_chunks_with_embeddings(document)
        self.repository.save_document(document, chunks)

        logger.info("Ingested knowledge document", extra={"session_id": doc_id})
        return document, len(chunks)

    def create_faq(
        self,
        question: str,
        answer: str,
        category: str = "general",
        tags: Optional[List[str]] = None,
        is_published: bool = True,
    ) -> FAQEntry:
        """Create a manual FAQ and index it as a searchable KnowledgeDocument."""
        cleaned_q = clean_text(question)
        cleaned_a = clean_text(answer)
        combined_text = f"Question: {cleaned_q}\nAnswer: {cleaned_a}"
        content_hash = compute_content_hash(combined_text)

        existing = self.repository.find_document_by_hash(content_hash)
        if existing is not None:
            raise DuplicateDocumentError(
                f"Duplicate FAQ detected (matches existing document '{existing.document_id}')."
            )

        now = datetime.now(timezone.utc)
        faq_id = f"faq-{uuid.uuid4().hex[:12]}"
        doc_id = f"doc-{uuid.uuid4().hex[:12]}"
        cleaned_tags = [t.strip() for t in (tags or []) if t.strip()]
        cleaned_category = category.strip() or "general"

        document = KnowledgeDocument(
            document_id=doc_id,
            title=cleaned_q[:120],
            source_name=f"{faq_id}.faq",
            source_type="faq",
            content=combined_text,
            content_hash=content_hash,
            file_size_bytes=len(combined_text.encode("utf-8")),
            category=cleaned_category,
            tags=cleaned_tags,
            is_published=is_published,
            version=1,
            version_history=[
                DocumentVersion(
                    version=1,
                    content_hash=content_hash,
                    updated_at=now,
                    note="Initial FAQ creation",
                )
            ],
            created_at=now,
            updated_at=now,
        )
        chunks = self._build_chunks_with_embeddings(document)
        self.repository.save_document(document, chunks)

        faq = FAQEntry(
            faq_id=faq_id,
            question=cleaned_q,
            answer=cleaned_a,
            category=cleaned_category,
            tags=cleaned_tags,
            is_published=is_published,
            version=1,
            document_id=doc_id,
            created_at=now,
            updated_at=now,
        )
        self.repository.save_faq(faq)
        return faq

    def update_document(
        self,
        document_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_published: Optional[bool] = None,
        note: str = "Updated knowledge document",
    ) -> KnowledgeDocument:
        """Update document content or metadata, incrementing version and re-chunking."""
        doc = self.repository.get_document(document_id)
        if doc is None:
            raise KnowledgeNotFoundError(f"Document '{document_id}' not found.")

        now = datetime.now(timezone.utc)
        if title is not None and title.strip():
            doc.title = title.strip()
        if category is not None and category.strip():
            doc.category = category.strip()
        if tags is not None:
            doc.tags = [t.strip() for t in tags if t.strip()]
        if is_published is not None:
            doc.is_published = is_published
        if content is not None and content.strip():
            doc.content = clean_text(content)
            doc.content_hash = compute_content_hash(doc.content)
            doc.file_size_bytes = len(doc.content.encode("utf-8"))

        doc.version += 1
        doc.updated_at = now
        doc.version_history.append(
            DocumentVersion(
                version=doc.version,
                content_hash=doc.content_hash,
                updated_at=now,
                note=note,
            )
        )
        chunks = self._build_chunks_with_embeddings(doc)
        self.repository.save_document(doc, chunks)
        return doc

    def set_publish_status(self, document_id: str, is_published: bool) -> KnowledgeDocument:
        """Publish or unpublish a knowledge document."""
        action = "Published" if is_published else "Unpublished"
        return self.update_document(
            document_id=document_id,
            is_published=is_published,
            note=f"{action} document",
        )

    def get_document(self, document_id: str) -> KnowledgeDocument:
        """Retrieve a document or raise KnowledgeNotFoundError."""
        doc = self.repository.get_document(document_id)
        if doc is None:
            raise KnowledgeNotFoundError(f"Document '{document_id}' not found.")
        return doc

    def list_documents(self) -> List[KnowledgeDocument]:
        """List all stored documents."""
        return self.repository.list_documents()

    def count_document_chunks(self, document_id: str) -> int:
        """Count chunks belonging to a specific document."""
        return sum(
            1 for chunk in self.repository.list_chunks() if chunk.document_id == document_id
        )

    def delete_document(self, document_id: str) -> None:
        """Delete a document and its chunks."""
        deleted = self.repository.delete_document(document_id)
        if not deleted:
            raise KnowledgeNotFoundError(f"Document '{document_id}' not found.")

    def list_faqs(self) -> List[FAQEntry]:
        """List all stored FAQs."""
        return self.repository.list_faqs()

    def update_faq(
        self,
        faq_id: str,
        question: Optional[str] = None,
        answer: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_published: Optional[bool] = None,
    ) -> FAQEntry:
        """Update an existing FAQ and re-index its linked KnowledgeDocument."""
        faq = self.repository.get_faq(faq_id)
        if faq is None:
            raise KnowledgeNotFoundError(f"FAQ '{faq_id}' not found.")

        now = datetime.now(timezone.utc)
        if question is not None and question.strip():
            faq.question = clean_text(question)
        if answer is not None and answer.strip():
            faq.answer = clean_text(answer)
        if category is not None and category.strip():
            faq.category = category.strip()
        if tags is not None:
            faq.tags = [t.strip() for t in tags if t.strip()]
        if is_published is not None:
            faq.is_published = is_published

        faq.version += 1
        faq.updated_at = now
        self.repository.save_faq(faq)

        if faq.document_id and self.repository.get_document(faq.document_id):
            combined_text = f"Question: {faq.question}\nAnswer: {faq.answer}"
            self.update_document(
                document_id=faq.document_id,
                title=faq.question[:120],
                content=combined_text,
                category=faq.category,
                tags=faq.tags,
                is_published=faq.is_published,
                note="Updated FAQ entry",
            )
        return faq

    def delete_faq(self, faq_id: str) -> None:
        """Delete an FAQ and its linked KnowledgeDocument/chunks."""
        faq = self.repository.get_faq(faq_id)
        if faq is None:
            raise KnowledgeNotFoundError(f"FAQ '{faq_id}' not found.")
        if faq.document_id:
            self.repository.delete_document(faq.document_id)
        self.repository.delete_faq(faq_id)

    def search(
        self,
        query: str,
        top_k: int | None = None,
        mode: RetrievalMode = "hybrid",
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        published_only: bool = True,
        source_type: Optional[str] = None,
        min_score: float = 0.0,
    ) -> List[RetrievedChunk]:
        """Search indexed knowledge chunks."""
        return self.retriever.search(
            query=query,
            top_k=top_k or self.settings.retrieval_top_k,
            mode=mode,
            category=category,
            tags=tags,
            published_only=published_only,
            source_type=source_type,
            min_score=min_score,
        )


@lru_cache
def get_knowledge_service() -> KnowledgeService:
    """Return shared KnowledgeService instance for the configured storage backend."""
    from app.repositories import factory

    settings = get_settings()
    return KnowledgeService(
        settings=settings,
        repository=factory.knowledge_repository(settings),
    )
