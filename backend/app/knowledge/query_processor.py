"""Query preprocessing, intent classification, and context-aware rewriting."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Literal, Optional

QueryIntent = Literal[
    "greeting",
    "follow_up",
    "policy_lookup",
    "faq_question",
    "general_query",
]

_GREETING_SET = {"hi", "hello", "hello diya", "hey", "hey diya", "good morning", "good evening"}
_FOLLOW_UP_PREFIXES = (
    "and ",
    "what about",
    "how about",
    "tell me more",
    "explain that",
    "more on",
    "what are their",
    "how much",
)
_SYNONYM_EXPANSIONS = {
    "sla": "sla uptime availability",
    "cost": "cost pricing price fee",
    "refund": "refund money back return",
    "hours": "hours schedule timing",
}
_TOKEN_RE = re.compile(r"[a-z0-9\u0d00-\u0d7f]+")
_FOLLOW_UP_FILLER = {
    "and", "what", "about", "how", "tell", "me", "more", "explain",
    "that", "it", "this", "on", "are", "their", "much", "does", "cost",
}


@dataclass(frozen=True)
class ProcessedQuery:
    """Normalized query with intent, expanded search terms, and follow-up context."""

    original_query: str
    normalized_query: str
    search_query: str
    intent: QueryIntent
    is_follow_up: bool = False
    keywords: List[str] = field(default_factory=list)


class QueryRewriter(ABC):
    """Interface for rule-based or future LLM-powered query preprocessing."""

    @abstractmethod
    def process(
        self,
        query: str,
        recent_user_messages: Optional[List[str]] = None,
    ) -> ProcessedQuery:
        """Clean, classify, and optionally rewrite a user query."""


class RuleBasedQueryProcessor(QueryRewriter):
    """Deterministic query cleaner, intent classifier, and follow-up resolver."""

    def _clean(self, text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text.strip())
        return cleaned

    def _classify_intent(self, normalized: str) -> QueryIntent:
        lower = normalized.lower().rstrip("?!.")
        if lower in _GREETING_SET:
            return "greeting"
        if any(lower.startswith(p) for p in _FOLLOW_UP_PREFIXES):
            return "follow_up"
        if len(lower.split()) <= 3 and any(w in lower for w in ("that", "it", "this", "more", "above")):
            return "follow_up"
        if any(w in lower for w in ("policy", "refund", "sla", "security", "compliance", "terms")):
            return "policy_lookup"
        if lower.endswith("?") or lower.startswith(("what", "how", "when", "where", "who", "can", "do", "does")):
            return "faq_question"
        return "general_query"

    def process(
        self,
        query: str,
        recent_user_messages: Optional[List[str]] = None,
    ) -> ProcessedQuery:
        normalized = self._clean(query)
        intent = self._classify_intent(normalized)
        is_follow_up = intent == "follow_up"

        # For very long inputs, focus on the core question if present
        bounded = normalized[:600]
        if len(normalized) > 250 and "?" in normalized[:250]:
            bounded = normalized[: normalized.index("?") + 1]
        raw_tokens = _TOKEN_RE.findall(bounded.lower())
        tokens = list(dict.fromkeys(raw_tokens))

        expanded_parts = [" ".join(tokens)] if len(raw_tokens) > 25 else [bounded]
        if is_follow_up and recent_user_messages:
            last_topic = self._clean(recent_user_messages[-1])[:200]
            if last_topic and last_topic.lower() != normalized.lower():
                extra_terms = [t for t in tokens if t not in _FOLLOW_UP_FILLER]
                expanded_parts = [last_topic, *extra_terms] if extra_terms else [last_topic]

        search_query = " ".join(expanded_parts)
        return ProcessedQuery(
            original_query=query,
            normalized_query=normalized,
            search_query=search_query,
            intent=intent,
            is_follow_up=is_follow_up,
            keywords=tokens,
        )
