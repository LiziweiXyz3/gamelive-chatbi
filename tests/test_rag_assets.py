from collections import Counter
from pathlib import Path

from app.metric_contracts import (
    METRIC_CONTRACTS,
    validate_metric_contracts,
    validate_question_metrics,
)
from app.query_engine import DuckDBQueryEngine
from app.rag_assets import extract_standard_sql, load_evaluation_questions, load_rag_chunks

ROOT = Path(__file__).parents[1]


def test_internal_metric_dictionary_matches_contract_source() -> None:
    chunks = load_rag_chunks(ROOT / "knowledge" / "business_metrics.md", prefix="METRIC")

    assert len(chunks) == 12
    assert {
        chunk.metadata["metric"]: tuple(chunk.metadata["aliases"])
        for chunk in chunks
    } == {
        metric: contract.aliases
        for metric, contract in METRIC_CONTRACTS.items()
    }
    assert all("## 定义" in chunk.content for chunk in chunks)
    assert all("## 计算公式" in chunk.content for chunk in chunks)
    assert all(chunk.metadata["version"] == "1.0" for chunk in chunks)


def test_sql_knowledge_contains_twenty_complete_examples() -> None:
    chunks = load_rag_chunks(ROOT / "knowledge" / "sql_examples.md", prefix="SQL")

    assert len(chunks) == 20
    assert all("## 用户问题" in chunk.content for chunk in chunks)
    assert all("## 分析思路" in chunk.content for chunk in chunks)
    assert all("## 标准SQL" in chunk.content for chunk in chunks)
    assert all("live_stream_hourly" in chunk.content for chunk in chunks)


def test_evaluation_set_has_required_category_distribution() -> None:
    questions = load_evaluation_questions(ROOT / "evaluation" / "questions.jsonl")
    distribution = Counter(item["category"] for item in questions)

    assert len(questions) == 20
    assert distribution == {
        "clarification": 6,
        "direct_query": 8,
        "diagnosis": 6,
    }
    assert all(
        not item["expected_sources"]
        for item in questions
        if item["category"] == "clarification"
    )
    assert all(
        source.startswith("SQL-")
        for item in questions
        for source in item["expected_sources"]
    )
    assert Counter(
        item["expected_action"]
        for item in questions
        if item["category"] == "clarification"
    ) == {
        "show_approved_contract": 4,
        "ask_metric_clarification": 1,
        "reject_unknown_metric": 1,
    }


def test_all_expected_sources_exist_in_rag_assets() -> None:
    business = load_rag_chunks(ROOT / "knowledge" / "business_metrics.md", prefix="METRIC")
    sql_examples = load_rag_chunks(ROOT / "knowledge" / "sql_examples.md", prefix="SQL")
    source_ids = {item.chunk_id for item in business + sql_examples}
    questions = load_evaluation_questions(ROOT / "evaluation" / "questions.jsonl")

    missing = {
        source_id
        for question in questions
        for source_id in question["expected_sources"]
        if source_id not in source_ids
    }
    assert missing == set()


def test_all_query_evaluation_questions_name_known_metric_aliases() -> None:
    questions = load_evaluation_questions(ROOT / "evaluation" / "questions.jsonl")

    for question in questions:
        if question["category"] == "clarification":
            continue
        matched = validate_question_metrics(
            question["question"],
            question["expected_metrics"],
        )
        assert matched


def test_all_twenty_gold_sql_examples_are_safe_and_executable(database_path: Path) -> None:
    sql_examples = load_rag_chunks(ROOT / "knowledge" / "sql_examples.md", prefix="SQL")
    engine = DuckDBQueryEngine(database_path, allowed_tables={"live_stream_hourly"})

    results = []
    for chunk in sql_examples:
        sql = extract_standard_sql(chunk)
        validate_metric_contracts(
            chunk.metadata["metrics"],
            sql,
            output_metric_map=chunk.metadata.get("metric_output_map", {}),
        )
        results.append(engine.execute(sql))

    assert len(results) == 20
    assert all(result.columns for result in results)


def test_income_diagnosis_example_returns_five_evidence_layers(database_path: Path) -> None:
    chunks = {
        chunk.chunk_id: chunk
        for chunk in load_rag_chunks(ROOT / "knowledge" / "sql_examples.md", prefix="SQL")
    }
    engine = DuckDBQueryEngine(
        database_path,
        allowed_tables={"live_stream_hourly"},
        max_rows=500,
        timeout_seconds=5,
    )

    result = engine.execute(extract_standard_sql(chunks["SQL-019"]))
    dimensions = {row["dimension"] for row in result.rows}
    anchor_rows = [row for row in result.rows if row["dimension"] == "主播平台收入"]
    core_revenue = next(
        row
        for row in result.rows
        if row["dimension"] == "核心指标" and row["item"] == "平台收入"
    )

    assert {"核心指标", "主播平台收入", "游戏平台收入", "时段曝光", "新客付费率"} <= dimensions
    assert min(anchor_rows, key=lambda row: row["change_value"])["item"] == "星河"
    assert core_revenue["change_pct"] < -30
