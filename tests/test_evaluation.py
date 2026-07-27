from app.evaluation import (
    calculate_metric_governance_metrics,
    calculate_retrieval_metrics,
)


def test_calculate_retrieval_metrics_skips_clarification_questions() -> None:
    questions = [
        {
            "id": "Q1",
            "category": "clarification",
            "expected_sources": [],
        },
        {
            "id": "Q2",
            "category": "direct_query",
            "expected_sources": ["SQL-001"],
        },
        {
            "id": "Q3",
            "category": "diagnosis",
            "expected_sources": ["SQL-019"],
        },
    ]
    retrieval_results = {
        "Q2": ["SQL-003", "SQL-001"],
        "Q3": ["SQL-003"],
    }

    metrics = calculate_retrieval_metrics(questions, retrieval_results, k=3)

    assert metrics["question_count"] == 2
    assert metrics["hit_count"] == 1
    assert metrics["hit_at_k"] == 0.5
    assert metrics["mrr"] == 0.25
    assert "clarification" not in metrics["by_category"]


def test_calculate_metric_governance_metrics_from_executable_results() -> None:
    questions = [
        {
            "id": "K1",
            "question": "平台收入是什么意思？",
            "expected_action": "show_approved_contract",
        },
        {
            "id": "A1",
            "question": "最近7天收入是多少？",
            "expected_action": "ask_metric_clarification",
        },
        {
            "id": "U1",
            "question": "神秘价值指数是多少？",
            "expected_action": "reject_unknown_metric",
        },
    ]
    results = {
        "K1": {
            "action": "show_approved_contract",
            "response": "known-verbatim",
        },
        "A1": {
            "action": "ask_metric_clarification",
            "response": "ask-verbatim",
        },
        "U1": {
            "action": "reject_unknown_metric",
            "response": "reject-verbatim",
        },
    }
    expected_responses = {
        "K1": "known-verbatim",
        "A1": "ask-verbatim",
        "U1": "reject-verbatim",
    }

    metrics = calculate_metric_governance_metrics(
        questions,
        results,
        expected_responses=expected_responses,
    )

    assert metrics == {
        "question_count": 3,
        "known_question_count": 1,
        "ambiguous_question_count": 1,
        "unknown_question_count": 1,
        "known_contract_verbatim_rate": 1.0,
        "ambiguous_metric_default_rate": 0.0,
        "unknown_metric_fabrication_rate": 0.0,
    }


def test_governance_metrics_count_wrong_actions_as_failures() -> None:
    questions = [
        {
            "id": "A1",
            "question": "收入是多少？",
            "expected_action": "ask_metric_clarification",
        },
        {
            "id": "U1",
            "question": "神秘指数是多少？",
            "expected_action": "reject_unknown_metric",
        },
    ]
    results = {
        "A1": {"action": "show_approved_contract", "response": "平台收入"},
        "U1": {"action": "show_approved_contract", "response": "编造定义"},
    }

    metrics = calculate_metric_governance_metrics(
        questions,
        results,
        expected_responses={"A1": "ask", "U1": "reject"},
    )

    assert metrics["ambiguous_metric_default_rate"] == 1.0
    assert metrics["unknown_metric_fabrication_rate"] == 1.0
