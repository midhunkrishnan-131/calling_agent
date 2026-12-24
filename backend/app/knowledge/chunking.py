"""Configurable boundary-aware text chunking service with rich metadata."""

from typing import List

from app.knowledge.models import KnowledgeChunk, KnowledgeDocument


class ChunkingError(Exception):
    """Raised when chunking configuration or input is invalid."""


class ChunkingService:
    """Splits KnowledgeDocuments into overlapping boundary-aware KnowledgeChunks."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100) -> None:
        if chunk_size < 1:
            raise ChunkingError("chunk_size must be at least 1.")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ChunkingError(
                "chunk_overlap must be >= 0 and strictly less than chunk_size."
            )
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def _find_split_end(self, text: str, start: int, max_end: int) -> int:
        """Prefer snapping chunk end to sentence or word boundary when feasible."""
        if max_end >= len(text):
            return len(text)
        window = text[start:max_end]
        min_keep = max(1, len(window) // 2)
        for sep in ("\n\n", ". ", "! ", "? ", "\n", " "):
            pos = window.rfind(sep)
            if pos >= min_keep:
                return start + pos + len(sep)
        return max_end

    def chunk_document(self, document: KnowledgeDocument) -> List[KnowledgeChunk]:
        """Split document content into overlapping chunks preserving metadata."""
        text = document.content.strip()
        if not text:
            return []

        chunks: List[KnowledgeChunk] = []
        start = 0
        index = 0

        while start < len(text):
            max_end = min(start + self.chunk_size, len(text))
            end = self._find_split_end(text, start, max_end)
            segment = text[start:end].strip()
            if segment:
                chunks.append(
                    KnowledgeChunk(
                        chunk_id=f"{document.document_id}::chunk-{index}",
                        document_id=document.document_id,
                        chunk_index=index,
                        content=segment,
                        metadata={
                            "document_id": document.document_id,
                            "title": document.title,
                            "source_name": document.source_name,
                            "source_type": document.source_type,
                            "category": document.category,
                            "tags": list(document.tags),
                            "is_published": document.is_published,
                            "version": document.version,
                            "chunk_index": index,
                            "char_start": start,
                            "char_end": end,
                            "word_count": len(segment.split()),
                        },
                    )
                )
                index += 1
            if end >= len(text):
                break
            next_start = max(start + 1, end - self.chunk_overlap)
            start = next_start

        return chunks
