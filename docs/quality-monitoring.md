# Diya AI 2.0 — Quality Monitoring & Regression Testing

## Unanswered Question Tracking

When `POST /api/v1/diya/chat` produces an ungrounded response (excluding simple greetings), `ConversationService` records an `UnansweredQuestion` containing:
- `question`
- `session_id`
- `timestamp`
- `retrieved_sources`
- `reason_for_fallback`

Administrators can review these in the **Quality & Evaluation** tab of the Admin Dashboard and convert useful questions directly into published FAQs (`POST /api/v1/evaluation/unanswered/{question_id}/convert-to-faq`).

## Regression Testing

After updating prompts or knowledge documents, administrators can rerun an evaluation dataset (`POST /api/v1/evaluation/runs`) and compare two runs (`POST /api/v1/evaluation/runs/compare`) to inspect:
- `pass_rate_delta`, `accuracy_heuristic_delta`, `retrieval_relevance_delta`, `latency_ms_delta`
- Per-case `regressions` and `improvements`

> [!NOTE]
> Diya never automatically publishes a new prompt or knowledge version based solely on evaluation scores; human review and explicit admin action are always required.
