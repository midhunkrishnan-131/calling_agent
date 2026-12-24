"""Knowledge repository interface and local persistent JSON store."""

import json
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.knowledge.models import (
    DocumentVersion,
    FAQEntry,
    KnowledgeChunk,
    KnowledgeDocument,
)


class KnowledgeRepository(ABC):
    """Abstract storage interface for documents, chunks, and FAQs."""

    @abstractmethod
    def save_document(
        self, document: KnowledgeDocument, chunks: List[KnowledgeChunk]
    ) -> None:
        """Persist a document and replace its chunks."""

    @abstractmethod
    def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Retrieve a document by ID."""

    @abstractmethod
    def find_document_by_hash(self, content_hash: str) -> Optional[KnowledgeDocument]:
        """Find an existing document matching the given content hash."""

    @abstractmethod
    def list_documents(self) -> List[KnowledgeDocument]:
        """List all stored documents."""

    @abstractmethod
    def delete_document(self, document_id: str) -> bool:
        """Delete a document and its chunks. Returns True if it existed."""

    @abstractmethod
    def list_chunks(self) -> List[KnowledgeChunk]:
        """Return all stored knowledge chunks."""

    @abstractmethod
    def save_faq(self, faq: FAQEntry) -> None:
        """Persist a manual FAQ entry."""

    @abstractmethod
    def list_faqs(self) -> List[FAQEntry]:
        """List all stored FAQ entries."""

    @abstractmethod
    def get_faq(self, faq_id: str) -> Optional[FAQEntry]:
        """Retrieve an FAQ by ID."""

    @abstractmethod
    def delete_faq(self, faq_id: str) -> bool:
        """Delete an FAQ entry by ID."""


class LocalKnowledgeRepository(KnowledgeRepository):
    """Local JSON file-backed repository so knowledge persists across restarts."""

    def __init__(self, store_path: str | Path) -> None:
        self._path = Path(store_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._documents: Dict[str, KnowledgeDocument] = {}
        self._chunks: Dict[str, List[KnowledgeChunk]] = {}
        self._faqs: Dict[str, FAQEntry] = {}
        self._load()

    def _serialize_dt(self, dt: datetime) -> str:
        return dt.isoformat()

    def _deserialize_dt(self, value: str) -> datetime:
        return datetime.fromisoformat(value)

    def _load(self) -> None:
        if not self._path.exists():
            return
        raw = self._path.read_text(encoding="utf-8").strip()
        if not raw:
            return
        data = json.loads(raw)

        for doc_data in data.get("documents", []):
            versions = [
                DocumentVersion(
                    version=v["version"],
                    content_hash=v["content_hash"],
                    updated_at=self._deserialize_dt(v["updated_at"]),
                    note=v.get("note", ""),
                )
                for v in doc_data.get("version_history", [])
            ]
            doc = KnowledgeDocument(
                document_id=doc_data["document_id"],
                title=doc_data["title"],
                source_name=doc_data["source_name"],
                source_type=doc_data["source_type"],
                content=doc_data["content"],
                content_hash=doc_data["content_hash"],
                file_size_bytes=doc_data["file_size_bytes"],
                category=doc_data.get("category", "general"),
                tags=doc_data.get("tags", []),
                is_published=doc_data.get("is_published", True),
                version=doc_data.get("version", 1),
                version_history=versions,
                created_at=self._deserialize_dt(doc_data["created_at"]),
                updated_at=self._deserialize_dt(doc_data["updated_at"]),
            )
            self._documents[doc.document_id] = doc

        for chunk_data in data.get("chunks", []):
            chunk = KnowledgeChunk(
                chunk_id=chunk_data["chunk_id"],
                document_id=chunk_data["document_id"],
                chunk_index=chunk_data["chunk_index"],
                content=chunk_data["content"],
                metadata=chunk_data.get("metadata", {}),
                embedding=chunk_data.get("embedding", []),
            )
            self._chunks.setdefault(chunk.document_id, []).append(chunk)

        for faq_data in data.get("faqs", []):
            faq = FAQEntry(
                faq_id=faq_data["faq_id"],
                question=faq_data["question"],
                answer=faq_data["answer"],
                category=faq_data.get("category", "general"),
                tags=faq_data.get("tags", []),
                is_published=faq_data.get("is_published", True),
                version=faq_data.get("version", 1),
                document_id=faq_data.get("document_id", ""),
                created_at=self._deserialize_dt(faq_data["created_at"]),
                updated_at=self._deserialize_dt(faq_data["updated_at"]),
            )
            self._faqs[faq.faq_id] = faq

    def _save(self) -> None:
        payload: Dict[str, Any] = {
            "documents": [
                {
                    "document_id": doc.document_id,
                    "title": doc.title,
                    "source_name": doc.source_name,
                    "source_type": doc.source_type,
                    "content": doc.content,
                    "content_hash": doc.content_hash,
                    "file_size_bytes": doc.file_size_bytes,
                    "category": doc.category,
                    "tags": doc.tags,
                    "is_published": doc.is_published,
                    "version": doc.version,
                    "version_history": [
                        {
                            "version": v.version,
                            "content_hash": v.content_hash,
                            "updated_at": self._serialize_dt(v.updated_at),
                            "note": v.note,
                        }
                        for v in doc.version_history
                    ],
                    "created_at": self._serialize_dt(doc.created_at),
                    "updated_at": self._serialize_dt(doc.updated_at),
                }
                for doc in self._documents.values()
            ],
            "chunks": [
                {
                    "chunk_id": c.chunk_id,
                    "document_id": c.document_id,
                    "chunk_index": c.chunk_index,
                    "content": c.content,
                    "metadata": c.metadata,
                    "embedding": c.embedding,
                }
                for chunk_list in self._chunks.values()
                for c in chunk_list
            ],
            "faqs": [
                {
                    "faq_id": f.faq_id,
                    "question": f.question,
                    "answer": f.answer,
                    "category": f.category,
                    "tags": f.tags,
                    "is_published": f.is_published,
                    "version": f.version,
                    "document_id": f.document_id,
                    "created_at": self._serialize_dt(f.created_at),
                    "updated_at": self._serialize_dt(f.updated_at),
                }
                for f in self._faqs.values()
            ],
        }
        temp_path = self._path.with_suffix(".tmp")
        temp_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        temp_path.replace(self._path)

    def save_document(
        self, document: KnowledgeDocument, chunks: List[KnowledgeChunk]
    ) -> None:
        self._documents[document.document_id] = document
        self._chunks[document.document_id] = list(chunks)
        self._save()

    def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        return self._documents.get(document_id)

    def find_document_by_hash(self, content_hash: str) -> Optional[KnowledgeDocument]:
        for doc in self._documents.values():
            if doc.content_hash == content_hash:
                return doc
        return None

    def list_documents(self) -> List[KnowledgeDocument]:
        return list(self._documents.values())

    def delete_document(self, document_id: str) -> bool:
        existed = document_id in self._documents
        self._documents.pop(document_id, None)
        self._chunks.pop(document_id, None)
        if existed:
            self._save()
        return existed

    def list_chunks(self) -> List[KnowledgeChunk]:
        return [
            chunk
            for chunk_list in self._chunks.values()
            for chunk in chunk_list
        ]

    def save_faq(self, faq: FAQEntry) -> None:
        self._faqs[faq.faq_id] = faq
        self._save()

    def list_faqs(self) -> List[FAQEntry]:
        return list(self._faqs.values())

    def get_faq(self, faq_id: str) -> Optional[FAQEntry]:
        return self._faqs.get(faq_id)

    def delete_faq(self, faq_id: str) -> bool:
        existed = faq_id in self._faqs
        self._faqs.pop(faq_id, None)
        if existed:
            self._save()
        return existed
