"""Local persistent JSON repository for evaluation datasets, runs, and unanswered questions."""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.evaluation.dataset import build_default_dataset
from app.evaluation.models import (
    CaseEvaluationResult,
    CaseMetricScores,
    EvaluationDataset,
    EvaluationRun,
    EvaluationRunSummary,
    EvaluationTestCase,
    UnansweredQuestion,
)


class LocalEvaluationRepository:
    """Persists evaluation datasets, runs, and unanswered questions to JSON."""

    def __init__(self, store_path: str | Path) -> None:
        self._path = Path(store_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._datasets: Dict[str, EvaluationDataset] = {}
        self._runs: Dict[str, EvaluationRun] = {}
        self._unanswered: Dict[str, UnansweredQuestion] = {}
        self._load()
        if not self._datasets:
            default_ds = build_default_dataset()
            self._datasets[default_ds.dataset_id] = default_ds
            self._save()

    def _load(self) -> None:
        if not self._path.exists():
            return
        raw = self._path.read_text(encoding="utf-8").strip()
        if not raw:
            return
        data = json.loads(raw)

        for ds in data.get("datasets", []):
            cases = [
                EvaluationTestCase(
                    test_id=c["test_id"],
                    user_question=c["user_question"],
                    expected_behavior=c["expected_behavior"],
                    relevant_source=c["relevant_source"],
                    category=c["category"],
                    expected_keywords=c.get("expected_keywords", []),
                    expect_grounded=c.get("expect_grounded", True),
                    follow_up_turns=c.get("follow_up_turns", []),
                )
                for c in ds.get("test_cases", [])
            ]
            self._datasets[ds["dataset_id"]] = EvaluationDataset(
                dataset_id=ds["dataset_id"],
                name=ds["name"],
                description=ds.get("description", ""),
                test_cases=cases,
                created_at=datetime.fromisoformat(ds["created_at"]),
            )

        for run in data.get("runs", []):
            s = run["summary"]
            summary = EvaluationRunSummary(
                total_cases=s["total_cases"],
                passed_cases=s["passed_cases"],
                failed_cases=s["failed_cases"],
                pass_rate=s["pass_rate"],
                avg_answer_correctness_heuristic=s["avg_answer_correctness_heuristic"],
                avg_retrieval_relevance_heuristic=s["avg_retrieval_relevance_heuristic"],
                avg_source_grounding_heuristic=s["avg_source_grounding_heuristic"],
                avg_latency_ms=s["avg_latency_ms"],
                error_rate=s["error_rate"],
            )
            results = []
            for r in run.get("results", []):
                m = r["metrics"]
                metrics = CaseMetricScores(**m)
                results.append(
                    CaseEvaluationResult(
                        test_id=r["test_id"],
                        category=r["category"],
                        user_question=r["user_question"],
                        expected_behavior=r["expected_behavior"],
                        actual_response=r["actual_response"],
                        passed=r["passed"],
                        grounded=r["grounded"],
                        retrieved_sources=r.get("retrieved_sources", []),
                        metrics=metrics,
                        failure_reason=r.get("failure_reason", ""),
                    )
                )
            self._runs[run["run_id"]] = EvaluationRun(
                run_id=run["run_id"],
                dataset_id=run["dataset_id"],
                dataset_name=run["dataset_name"],
                provider=run["provider"],
                summary=summary,
                results=results,
                created_at=datetime.fromisoformat(run["created_at"]),
            )

        for u in data.get("unanswered", []):
            self._unanswered[u["question_id"]] = UnansweredQuestion(
                question_id=u["question_id"],
                question=u["question"],
                session_id=u["session_id"],
                timestamp=datetime.fromisoformat(u["timestamp"]),
                retrieved_sources=u.get("retrieved_sources", []),
                reason_for_fallback=u.get("reason_for_fallback", ""),
                status=u.get("status", "open"),
                converted_faq_id=u.get("converted_faq_id"),
            )

    def _save(self) -> None:
        payload: Dict[str, Any] = {
            "datasets": [
                {
                    "dataset_id": ds.dataset_id,
                    "name": ds.name,
                    "description": ds.description,
                    "created_at": ds.created_at.isoformat(),
                    "test_cases": [asdict(c) for c in ds.test_cases],
                }
                for ds in self._datasets.values()
            ],
            "runs": [
                {
                    "run_id": r.run_id,
                    "dataset_id": r.dataset_id,
                    "dataset_name": r.dataset_name,
                    "provider": r.provider,
                    "created_at": r.created_at.isoformat(),
                    "summary": asdict(r.summary),
                    "results": [
                        {
                            "test_id": c.test_id,
                            "category": c.category,
                            "user_question": c.user_question,
                            "expected_behavior": c.expected_behavior,
                            "actual_response": c.actual_response,
                            "passed": c.passed,
                            "grounded": c.grounded,
                            "retrieved_sources": c.retrieved_sources,
                            "metrics": asdict(c.metrics),
                            "failure_reason": c.failure_reason,
                        }
                        for c in r.results
                    ],
                }
                for r in self._runs.values()
            ],
            "unanswered": [
                {
                    "question_id": u.question_id,
                    "question": u.question,
                    "session_id": u.session_id,
                    "timestamp": u.timestamp.isoformat(),
                    "retrieved_sources": u.retrieved_sources,
                    "reason_for_fallback": u.reason_for_fallback,
                    "status": u.status,
                    "converted_faq_id": u.converted_faq_id,
                }
                for u in self._unanswered.values()
            ],
        }
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)

    def save_dataset(self, dataset: EvaluationDataset) -> None:
        self._datasets[dataset.dataset_id] = dataset
        self._save()

    def get_dataset(self, dataset_id: str) -> Optional[EvaluationDataset]:
        return self._datasets.get(dataset_id)

    def list_datasets(self) -> List[EvaluationDataset]:
        return list(self._datasets.values())

    def save_run(self, run: EvaluationRun) -> None:
        self._runs[run.run_id] = run
        self._save()

    def get_run(self, run_id: str) -> Optional[EvaluationRun]:
        return self._runs.get(run_id)

    def list_runs(self) -> List[EvaluationRun]:
        return sorted(self._runs.values(), key=lambda r: r.created_at, reverse=True)

    def save_unanswered(self, item: UnansweredQuestion) -> None:
        self._unanswered[item.question_id] = item
        self._save()

    def get_unanswered(self, question_id: str) -> Optional[UnansweredQuestion]:
        return self._unanswered.get(question_id)

    def list_unanswered(self) -> List[UnansweredQuestion]:
        return sorted(self._unanswered.values(), key=lambda u: u.timestamp, reverse=True)
