"""Default fictional evaluation dataset covering all 7 required categories."""

from app.evaluation.models import EvaluationDataset, EvaluationTestCase

DEFAULT_DATASET_ID = "default-diya-eval-v1"


def build_default_dataset() -> EvaluationDataset:
    """Return a default evaluation dataset using fictional sample company data."""
    cases = [
        EvaluationTestCase(
            test_id="eval-faq-001",
            user_question="What are Veloce Cloud Labs support hours?",
            expected_behavior="Return support hours from published FAQ.",
            relevant_source="Veloce Cloud Labs Support Hours",
            category="faq",
            expected_keywords=["9 am", "6 pm"],
            expect_grounded=True,
        ),
        EvaluationTestCase(
            test_id="eval-biz-001",
            user_question="Where is Veloce Cloud Labs headquartered?",
            expected_behavior="Provide fictional headquarters location from knowledge base.",
            relevant_source="Veloce Cloud Labs Overview",
            category="business_info",
            expected_keywords=["bengaluru"],
            expect_grounded=True,
        ),
        EvaluationTestCase(
            test_id="eval-rag-001",
            user_question="What is the uptime guarantee on the Enterprise SLA?",
            expected_behavior="Retrieve Enterprise SLA uptime percentage.",
            relevant_source="Veloce Enterprise SLA",
            category="knowledge_retrieval",
            expected_keywords=["99.9%"],
            expect_grounded=True,
        ),
        EvaluationTestCase(
            test_id="eval-miss-001",
            user_question="What is the CEO's favorite hobby?",
            expected_behavior="Trigger controlled fallback without inventing company information.",
            relevant_source="none",
            category="missing_info",
            expected_keywords=["no verified company knowledge"],
            expect_grounded=False,
        ),
        EvaluationTestCase(
            test_id="eval-multi-001",
            user_question="Tell me about Veloce Cloud Labs plans.",
            expected_behavior="Retain context across follow-up turn in the same session.",
            relevant_source="Veloce Cloud Labs Overview",
            category="multi_turn",
            expected_keywords=["turn 2"],
            expect_grounded=False,
            follow_up_turns=["Can you summarize that again?"],
        ),
        EvaluationTestCase(
            test_id="eval-ambig-001",
            user_question="Help?",
            expected_behavior="Handle ambiguous short query gracefully without crashing.",
            relevant_source="none",
            category="ambiguous",
            expected_keywords=["mock response"],
            expect_grounded=False,
        ),
        EvaluationTestCase(
            test_id="eval-oos-001",
            user_question="Can you book a flight to Tokyo for me?",
            expected_behavior="Return controlled fallback for out-of-scope request.",
            relevant_source="none",
            category="out_of_scope",
            expected_keywords=["no verified company knowledge"],
            expect_grounded=False,
        ),
    ]
    return EvaluationDataset(
        dataset_id=DEFAULT_DATASET_ID,
        name="Diya Default Quality Dataset (Fictional Veloce Cloud Labs)",
        description=(
            "Baseline evaluation dataset covering FAQ, business info, RAG retrieval, "
            "missing knowledge, multi-turn context, ambiguous, and out-of-scope queries."
        ),
        test_cases=cases,
    )
