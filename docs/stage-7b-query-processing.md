# Diya AI 2.0 — Stage 7B: Query Processing

Implemented in `app/knowledge/query_processor.py`:

- **`QueryRewriter` (ABC):** Clean interface allowing a future LLM-powered rewriter without introducing an LLM dependency now.
- **`RuleBasedQueryProcessor`:**
  - Normalizes whitespace and bounds query length (`600` chars) for safe retrieval.
  - Classifies intent (`greeting`, `follow_up`, `policy_lookup`, `faq_question`, `general_query`).
  - Resolves follow-up queries (`"Tell me more about that"`) by appending the prior user turn from `ContextManager`.
  - Applies deterministic domain synonym expansion (`sla`, `cost`, `refund`, `hours`).
