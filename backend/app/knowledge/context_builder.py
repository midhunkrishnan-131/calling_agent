"""Context construction: deduplication, adjacent chunk merging, and size limits."""

from dataclasses import dataclass
from typing import List

from app.knowledge.models import RetrievedChunk


@dataclass(frozen=True)
class ConstructedContext:
    """Bounded, deduplicated evidence context built from retrieved chunks."""

    context_text: str
    selected_chunks: List[RetrievedChunk]
    merged_count: int
    deduplicated_count: int


class ContextBuilder:
    """Builds clean, non-redundant context within a character budget."""

    def __init__(self, max_context_chars: int = 1800) -> None:
        self.max_context_chars = max(100, max_context_chars)

    def build(self, chunks: List[RetrievedChunk]) -> ConstructedContext:
        if not chunks:
            return ConstructedContext("", [], 0, 0)

        seen_texts: set[str] = set()
        unique_chunks: List[RetrievedChunk] = []
        dedup_count = 0

        for ch in chunks:
            norm = " ".join(ch.content.lower().split())
            if norm in seen_texts:
                dedup_count += 1
                continue
            seen_texts.add(norm)
            unique_chunks.append(ch)

        # Merge adjacent chunks from the same document when consecutive
        merged: List[RetrievedChunk] = []
        merge_count = 0
        for ch in unique_chunks:
            idx = ch.metadata.get("chunk_index")
            if (
                merged
                and merged[-1].document_id == ch.document_id
                and isinstance(idx, int)
                and merged[-1].metadata.get("chunk_index") == idx - 1
            ):
                prev = merged[-1]
                combined = f"{prev.content} {ch.content}".strip()
                if len(combined) <= self.max_context_chars:
                    new_meta = dict(prev.metadata)
                    new_meta["chunk_index"] = idx
                    merged[-1] = RetrievedChunk(
                        chunk_id=f"{prev.chunk_id}+{ch.chunk_index if hasattr(ch, 'chunk_index') else idx}",
                        document_id=prev.document_id,
                        content=combined,
                        score=max(prev.score, ch.score),
                        retrieval_mode=prev.retrieval_mode,
                        metadata=new_meta,
                    )
                    merge_count += 1
                    continue
            merged.append(ch)

        selected: List[RetrievedChunk] = []
        parts: List[str] = []
        total_len = 0

        for ch in merged:
            addition = ch.content
            sep_len = 3 if parts else 0
            if total_len + sep_len + len(addition) > self.max_context_chars:
                if not selected:
                    truncated = addition[: self.max_context_chars].strip()
                    parts.append(truncated)
                    selected.append(ch)
                break
            parts.append(addition)
            selected.append(ch)
            total_len += sep_len + len(addition)

        return ConstructedContext(
            context_text=" | ".join(parts),
            selected_chunks=selected,
            merged_count=merge_count,
            deduplicated_count=dedup_count,
        )
