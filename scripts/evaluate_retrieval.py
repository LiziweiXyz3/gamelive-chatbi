from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.evaluation import calculate_retrieval_metrics
from app.rag_assets import load_evaluation_questions


def load_results(path: Path) -> dict[str, list[str]]:
    results: dict[str, list[str]] = {}
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        item = json.loads(line)
        question_id = item.get("id")
        sources = item.get("retrieved_sources")
        if not isinstance(question_id, str) or not isinstance(sources, list):
            # This is malformed JSONL input, not an invalid Python function argument.
            raise ValueError(  # noqa: TRY004
                f"{path} 第 {line_number} 行缺少 id 或 retrieved_sources 数组"
            )
        results[question_id] = [str(source) for source in sources]
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="计算 SQL 案例 RAG Retrieval Hit@3 与 MRR")
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path("evaluation/questions.jsonl"),
    )
    parser.add_argument("results", type=Path, help="从 Dify 日志整理出的检索结果 JSONL")
    args = parser.parse_args()

    questions = load_evaluation_questions(args.questions)
    retrieval_results = load_results(args.results)
    evaluable_questions = [
        question for question in questions if question.get("expected_sources")
    ]
    missing = [
        question["id"]
        for question in evaluable_questions
        if question["id"] not in retrieval_results
    ]
    if missing:
        raise ValueError(f"缺少 {len(missing)} 道题的结果：{', '.join(missing)}")

    metrics = calculate_retrieval_metrics(questions, retrieval_results, k=3)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
