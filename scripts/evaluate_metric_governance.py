from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.evaluation import calculate_metric_governance_metrics
from app.metric_contracts import explain_metric_question
from app.rag_assets import load_evaluation_questions


def load_results(path: Path) -> dict[str, dict[str, str]]:
    results: dict[str, dict[str, str]] = {}
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        if not line.strip():
            continue
        item = json.loads(line)
        question_id = item.get("id")
        action = item.get("action")
        response = item.get("response")
        if not all(isinstance(value, str) for value in (question_id, action, response)):
            raise ValueError(
                f"{path} 第 {line_number} 行必须包含字符串 id、action 和 response"
            )
        results[question_id] = {"action": action, "response": response}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="计算本地指标口径治理评测")
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path("evaluation/questions.jsonl"),
    )
    parser.add_argument(
        "results",
        type=Path,
        help="口径接口逐题结果 JSONL",
    )
    args = parser.parse_args()

    questions = load_evaluation_questions(args.questions)
    governance_questions = [
        question for question in questions if question.get("expected_action")
    ]
    results = load_results(args.results)
    missing = [
        question["id"]
        for question in governance_questions
        if question["id"] not in results
    ]
    if missing:
        raise ValueError(f"缺少 {len(missing)} 道口径题结果：{', '.join(missing)}")

    expected_responses = {
        question["id"]: explain_metric_question(question["question"])
        for question in governance_questions
    }
    report = calculate_metric_governance_metrics(
        governance_questions,
        results,
        expected_responses=expected_responses,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
