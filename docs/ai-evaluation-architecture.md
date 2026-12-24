# Diya AI 2.0 — AI Evaluation Architecture

The AI Evaluation and Quality Monitoring module extends the existing Diya AI 2.0 backend without modifying core RAG or conversation contracts.

## Components

- **Models & Dataset (`app/evaluation/models.py`, `app/evaluation/dataset.py`)**: Defines `EvaluationDataset`, `EvaluationTestCase`, `CaseMetricScores`, `EvaluationRun`, and `UnansweredQuestion`, plus a seeded baseline dataset using fictional company data (`Veloce Cloud Labs`) across 7 categories (`faq`, `business_info`, `knowledge_retrieval`, `missing_info`, `multi_turn`, `ambiguous`, `out_of_scope`).
- **Metrics (`app/evaluation/metrics.py`)**: Computes deterministic heuristic metrics and keeps `human_reviewed` / `human_score` fields separate.
- **Runner (`app/evaluation/runner.py`)**: Runs each test case against an isolated `ConversationEngine` using the active `PromptManager`, `KnowledgeRetriever`, and `AIProvider`.
- **Storage (`app/repositories/evaluation_store.py`)**: Persists datasets, runs, and unanswered questions to `data/evaluation_store.json`.
- **Service & API (`app/services/evaluation_service.py`, `app/api/routes/evaluation.py`)**: Exposes dataset management, evaluation execution, run comparison, and unanswered-to-FAQ conversion.
