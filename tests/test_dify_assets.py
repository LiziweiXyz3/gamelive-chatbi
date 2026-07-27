from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]


def test_dify_chatflow_dsl_contains_required_nodes_and_portable_placeholders() -> None:
    dsl = yaml.safe_load((ROOT / "dify" / "chatflow.yml").read_text(encoding="utf-8"))
    nodes = dsl["workflow"]["graph"]["nodes"]
    node_types = [node["data"]["type"] for node in nodes]

    assert dsl["kind"] == "app"
    assert dsl["app"]["mode"] == "advanced-chat"
    assert node_types.count("knowledge-retrieval") == 1
    assert {
        "start",
        "question-classifier",
        "llm",
        "http-request",
        "answer",
    } <= set(node_types)
    retrieval_node = next(
        node for node in nodes if node["data"]["type"] == "knowledge-retrieval"
    )
    assert retrieval_node["id"] == "kb_sql"
    assert retrieval_node["data"]["dataset_ids"] == []

    node_id_list = [node["id"] for node in nodes]
    assert len(node_id_list) == len(set(node_id_list))
    node_ids = set(node_id_list)
    assert "answer_metric_contract" in node_ids
    assert "metric_contract_api" in node_ids
    assert "compose_final_answer" in node_ids
    assert "kb_metric" not in node_ids
    assert "kb_business_query" not in node_ids
    assert "metric_answer" not in node_ids

    serialized = yaml.safe_dump(dsl, allow_unicode=True)
    obsolete_metric_node = "业务指标" + "RAG"
    obsolete_dataset_name = "直播业务" + "知识库"
    assert obsolete_metric_node not in serialized
    assert obsolete_dataset_name not in serialized


def test_dify_chatflow_routes_only_sql_queries_through_sql_rag() -> None:
    dsl = yaml.safe_load((ROOT / "dify" / "chatflow.yml").read_text(encoding="utf-8"))
    graph = dsl["workflow"]["graph"]
    node_id_list = [node["id"] for node in graph["nodes"]]
    assert len(node_id_list) == len(set(node_id_list))
    node_ids = set(node_id_list)
    nodes = {node["id"]: node for node in graph["nodes"]}
    edges = {
        (edge["source"], edge["sourceHandle"], edge["target"])
        for edge in graph["edges"]
    }
    assert all(
        edge["source"] in node_ids and edge["target"] in node_ids
        for edge in graph["edges"]
    )

    classifier = nodes["classifier"]["data"]
    assert [item["id"] for item in classifier["classes"]] == [
        "direct_query",
        "diagnosis",
        "metric_definition",
        "needs_clarification",
        "unsupported",
    ]
    assert edges == {
        ("start", "source", "classifier"),
        ("classifier", "direct_query", "kb_sql"),
        ("classifier", "diagnosis", "kb_sql"),
        ("kb_sql", "source", "sql_generator"),
        ("sql_generator", "source", "query_api"),
        ("query_api", "source", "analysis_answer"),
        ("query_api", "source", "compose_final_answer"),
        ("analysis_answer", "source", "compose_final_answer"),
        ("compose_final_answer", "source", "answer_analysis"),
        ("classifier", "metric_definition", "metric_contract_api"),
        ("classifier", "needs_clarification", "metric_contract_api"),
        ("metric_contract_api", "source", "answer_metric_contract"),
        ("classifier", "unsupported", "answer_unsupported"),
    }


def test_metric_contract_branch_is_authenticated_and_deterministic() -> None:
    dsl = yaml.safe_load((ROOT / "dify" / "chatflow.yml").read_text(encoding="utf-8"))
    nodes = {node["id"]: node for node in dsl["workflow"]["graph"]["nodes"]}

    metric_api = nodes["metric_contract_api"]["data"]
    assert metric_api["type"] == "http-request"
    assert metric_api["method"] == "post"
    assert metric_api["url"] == "{{#env.chatbi_api_base_url#}}/api/metrics/explain"
    assert metric_api["body"] == {
        "type": "json",
        "data": '{"question":"{{#sys.query#}}"}',
    }
    assert "X-API-Key:{{#env.chatbi_api_key#}}" in metric_api["headers"]
    assert nodes["answer_metric_contract"]["data"]["answer"] == (
        "{{#metric_contract_api.body#}}"
    )


def test_dify_dsl_defines_api_endpoint_and_secret_as_environment_variables() -> None:
    dsl = yaml.safe_load((ROOT / "dify" / "chatflow.yml").read_text(encoding="utf-8"))
    variables = {
        item["name"]: item for item in dsl["workflow"]["environment_variables"]
    }

    assert variables["chatbi_api_base_url"]["value_type"] == "string"
    assert variables["chatbi_api_key"]["value_type"] == "secret"


def test_sql_generator_contract_includes_traceable_rag_fields() -> None:
    dsl = yaml.safe_load((ROOT / "dify" / "chatflow.yml").read_text(encoding="utf-8"))
    nodes = dsl["workflow"]["graph"]["nodes"]
    generator = next(node for node in nodes if node["id"] == "sql_generator")
    prompt = "\n".join(item["text"] for item in generator["data"]["prompt_template"])

    for field in (
        "intent",
        "query_type",
        "sql",
        "chart_type",
        "x_field",
        "y_field",
        "metrics_used",
        "metric_output_map",
        "retrieved_examples",
    ):
        assert field in prompt

    user_prompt = next(
        item["text"]
        for item in generator["data"]["prompt_template"]
        if item["role"] == "user"
    )
    assert user_prompt.strip() == (
        "用户问题：{{#sys.query#}}\n"
        "相似SQL案例：{{#kb_sql.result#}}"
    )
    assert "gift_gmv,platform_revenue,exposure_uv,viewer_uv,payer_uv" in prompt

    node_map = {node["id"]: node for node in nodes}
    assert node_map["query_api"]["data"]["body"]["data"] == (
        "{{#sql_generator.text#}}"
    )
    analysis_prompt = "\n".join(
        item["text"]
        for item in node_map["analysis_answer"]["data"]["prompt_template"]
    )
    assert analysis_prompt.startswith("先读取“SQL生成结果”中的 query_type")
    assert "{{#sql_generator.text#}}" in analysis_prompt
    assert "diagnosis：才输出证据、原因排序和建议" in analysis_prompt
    assert "原样展示" not in analysis_prompt

    composer = node_map["compose_final_answer"]["data"]
    assert composer["type"] == "code"
    assert composer["code_language"] == "python3"
    assert composer["variables"] == [
        {
            "value_selector": ["query_api", "body"],
            "variable": "api_body",
        },
        {
            "value_selector": ["analysis_answer", "text"],
            "variable": "analysis",
        },
    ]
    code = composer["code"]
    assert 'payload["metric_definitions"]' in code
    assert 'blocks = [analysis, "## 口径补充"]' in code
    assert "口径补充" in code
    for field in ("name", "definition", "formula", "unit"):
        assert f"definition['{field}']" in code
    for field in ("metric", "aliases", "field", "time_grain_note", "owner", "version"):
        assert f"definition['{field}']" not in code
    assert node_map["answer_analysis"]["data"]["answer"] == (
        "{{#compose_final_answer.result#}}"
    )


@pytest.mark.parametrize("filename", ["chatflow.yml", "chatflow_v2.yml"])
def test_diagnosis_sql_prompt_declares_every_output_metric(filename: str) -> None:
    dsl = yaml.safe_load((ROOT / "dify" / filename).read_text(encoding="utf-8"))
    generator = next(
        node
        for node in dsl["workflow"]["graph"]["nodes"]
        if node["id"] == "sql_generator"
    )
    prompt = "\n".join(
        item["text"] for item in generator["data"]["prompt_template"]
    )

    assert '"platform_revenue", "exposure_uv", "payer_uv", "pay_rate", "arppu", "new_pay_rate"' in prompt
    assert "不得遗漏 SQL 输出的指标" in prompt
    assert "metric_output_map" in prompt


@pytest.mark.parametrize("filename", ["chatflow.yml", "chatflow_v2.yml"])
def test_sql_generator_and_answer_prompt_use_query_type(filename: str) -> None:
    dsl = yaml.safe_load((ROOT / "dify" / filename).read_text(encoding="utf-8"))
    nodes = {node["id"]: node["data"] for node in dsl["workflow"]["graph"]["nodes"]}
    sql_prompt = "\n".join(
        item["text"] for item in nodes["sql_generator"]["prompt_template"]
    )
    analysis_prompt = "\n".join(
        item["text"] for item in nodes["analysis_answer"]["prompt_template"]
    )

    assert "query_type" in sql_prompt
    assert "total、trend_detail、comparison、diagnosis" in sql_prompt
    assert "总额类查询不得按 stat_date 分组" in sql_prompt
    assert "只有 diagnosis 才输出原因和建议" in sql_prompt
    assert "{{#sql_generator.text#}}" in analysis_prompt
