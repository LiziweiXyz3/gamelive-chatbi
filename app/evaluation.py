from __future__ import annotations

from collections import defaultdict
from typing import Any


def calculate_metric_governance_metrics(
    questions: list[dict[str, Any]],
    results: dict[str, dict[str, str]],
    *,
    expected_responses: dict[str, str],
) -> dict[str, Any]:
    action_groups = {
        "show_approved_contract": [],
        "ask_metric_clarification": [],
        "reject_unknown_metric": [],
    }
    for question in questions:
        action = question.get("expected_action")
        if action in action_groups:
            action_groups[action].append(question)

    def exact_success(question: dict[str, Any]) -> bool:
        question_id = question["id"]
        result = results.get(question_id, {})
        return (
            result.get("action") == question["expected_action"]
            and result.get("response") == expected_responses.get(question_id)
        )

    known = action_groups["show_approved_contract"]
    ambiguous = action_groups["ask_metric_clarification"]
    unknown = action_groups["reject_unknown_metric"]
    known_successes = sum(exact_success(question) for question in known)
    ambiguous_failures = sum(not exact_success(question) for question in ambiguous)
    unknown_failures = sum(not exact_success(question) for question in unknown)

    return {
        "question_count": len(known) + len(ambiguous) + len(unknown),
        "known_question_count": len(known),
        "ambiguous_question_count": len(ambiguous),
        "unknown_question_count": len(unknown),
        "known_contract_verbatim_rate": (
            round(known_successes / len(known), 4) if known else 0.0
        ),
        "ambiguous_metric_default_rate": (
            round(ambiguous_failures / len(ambiguous), 4) if ambiguous else 0.0
        ),
        "unknown_metric_fabrication_rate": (
            round(unknown_failures / len(unknown), 4) if unknown else 0.0
        ),
    }


def calculate_retrieval_metrics(
    questions: list[dict[str, Any]],
    retrieval_results: dict[str, list[str]],
    *,
    k: int = 3,
) -> dict[str, Any]:
    if k <= 0:
        raise ValueError("k必须大于0")

    evaluable_questions = [
        question for question in questions if question.get("expected_sources")
    ]
    category_stats: dict[str, dict[str, float]] = defaultdict(
        lambda: {"question_count": 0, "hit_count": 0, "reciprocal_rank_sum": 0.0}
    )
    total_hits = 0
    reciprocal_rank_sum = 0.0

    for question in evaluable_questions:
        question_id = question["id"]
        category = question["category"]
        expected = set(question["expected_sources"])
        retrieved = retrieval_results.get(question_id, [])[:k]

        reciprocal_rank = 0.0
        for rank, source_id in enumerate(retrieved, start=1):
            if source_id in expected:
                reciprocal_rank = 1 / rank
                break
        hit = reciprocal_rank > 0

        total_hits += int(hit)
        reciprocal_rank_sum += reciprocal_rank
        stats = category_stats[category]
        stats["question_count"] += 1
        stats["hit_count"] += int(hit)
        stats["reciprocal_rank_sum"] += reciprocal_rank

    question_count = len(evaluable_questions)
    by_category = {}
    for category, stats in sorted(category_stats.items()):
        count = int(stats["question_count"])
        by_category[category] = {
            "question_count": count,
            "hit_count": int(stats["hit_count"]),
            "hit_at_k": round(stats["hit_count"] / count, 4) if count else 0.0,
            "mrr": round(stats["reciprocal_rank_sum"] / count, 4) if count else 0.0,
        }

    return {
        "k": k,
        "question_count": question_count,
        "hit_count": total_hits,
        "hit_at_k": round(total_hits / question_count, 4) if question_count else 0.0,
        "mrr": round(reciprocal_rank_sum / question_count, 4) if question_count else 0.0,
        "by_category": by_category,
    }
