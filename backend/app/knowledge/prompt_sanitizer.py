"""Prompt-injection sanitization for retrieved knowledge chunks."""

import re

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior)\s+instructions?", re.IGNORECASE),
    re.compile(r"forget\s+(everything|all|your\s+instructions?)", re.IGNORECASE),
    re.compile(r"override\s+(system|safety|previous)\s+", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(system\s+prompt|api\s+key|secret|instructions|credentials)", re.IGNORECASE),
    re.compile(r"^\s*(system|assistant|developer)\s*:", re.IGNORECASE | re.MULTILINE),
    re.compile(r"<\s*/?\s*(retrieved_evidence|system|prompt|instructions)\s*>", re.IGNORECASE),
    re.compile(r"\[RETRIEVED KNOWLEDGE FACTS\]", re.IGNORECASE),
    re.compile(r"\[NO RELEVANT KNOWLEDGE FOUND\]", re.IGNORECASE),
)


def sanitize_retrieved_evidence(text: str) -> str:
    """Neutralize potential prompt-injection directives inside retrieved document text."""
    sanitized = text
    for pattern in _INJECTION_PATTERNS:
        sanitized = pattern.sub("[filtered-directive]", sanitized)
    return sanitized.strip()
