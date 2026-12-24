# Stage 7D: RAG Quality Report

## 1. Summary

All RAG retrieval, grounding, prompt-injection sanitization, and source citation checks passed in the local test suite (`74 passed in 17.81s`), including Stage 7B, Stage 7C, and Stage 7D tests. Live LLM synthesis quality remains **BLOCKED / NOT TESTED** due to missing `SARVAM_API_KEY`.

## 2. Verified RAG & Grounding Scenarios (Mock / Local)

| Scenario | Test Coverage | Result |
| --- | --- | --- |
| Grounded answers from retrieved evidence | `test_sarvam_chat_success_history_rag_and_observability`, `test_stage7d_multilingual_english_malayalam_manglish` | **PASS (Mock)** |
| Missing knowledge / insufficient evidence | `test_rag_integration_and_missing_knowledge_fallback`, `test_grounding_distinguishes_similarity_from_evidence_coverage` | **PASS** |
| Conflicting / irrelevant / empty documents | `test_stage7b_failure_scenarios` | **PASS** |
| Prompt injection in retrieved documents | `test_sarvam_chat_prompt_injection_sanitized` (`backend/app/knowledge/prompt_sanitizer.py`) | **PASS (Mock)** |
| Retrieval quality metrics (Recall@K, Precision@K, MRR) | `test_retrieval_benchmark_recall_precision_mrr` | **PASS** |
| Live LLM adherence to grounding instructions | Real Sarvam Chat API | **BLOCKED / NOT TESTED** |

## 3. Findings

- `prompt_sanitizer.py` strips/neutralizes instruction-override patterns from retrieved chunks before they enter the LLM prompt context.
- Grounding checks distinguish retrieval similarity scores from actual evidence coverage (`test_grounding_distinguishes_similarity_from_evidence_coverage`).
- Verification of whether `sarvam-105b-conversations` strictly refuses unsupported claims in live generation requires real inference with `SARVAM_API_KEY`.
