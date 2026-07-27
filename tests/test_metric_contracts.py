import pytest

from app.metric_contracts import (
    METRIC_CONTRACTS,
    MetricContractError,
    explain_metric_question,
    validate_metric_contracts,
    validate_question_metrics,
)


def test_returns_fixed_definition_for_known_metric() -> None:
    definitions = validate_metric_contracts(
        ["platform_revenue"],
        "SELECT SUM(platform_revenue) AS platform_revenue FROM live_stream_hourly",
    )
    assert definitions == [
        {
            "metric": "platform_revenue",
            "name": "平台收入",
            "aliases": ["平台收入"],
            "field": "platform_revenue",
            "definition": "平台从礼物流水中获得的收入。",
            "formula": "SUM(platform_revenue)",
            "unit": "元",
            "time_grain_note": "按stat_date统计，周环比使用数据最大日期向前滚动7天。",
            "owner": "数据负责人",
            "version": "1.0",
        }
    ]


def test_rejects_unknown_metric() -> None:
    with pytest.raises(MetricContractError, match="未知指标"):
        validate_metric_contracts(
            ["made_up_metric"],
            "SELECT SUM(platform_revenue) FROM live_stream_hourly",
        )


def test_rejects_declared_metric_when_sql_omits_required_field() -> None:
    with pytest.raises(MetricContractError, match="未使用所需字段"):
        validate_metric_contracts(
            ["platform_revenue"],
            "SELECT SUM(gift_gmv) FROM live_stream_hourly",
        )


def test_rejects_wrong_aggregate_formula_for_declared_output() -> None:
    with pytest.raises(MetricContractError, match="公式"):
        validate_metric_contracts(
            ["platform_revenue"],
            "SELECT MAX(platform_revenue) AS platform_revenue FROM live_stream_hourly",
        )


@pytest.mark.parametrize(
    "expression",
    [
        "SUM(platform_revenue) * 2",
        "SUM(platform_revenue) - SUM(platform_revenue)",
        "SUM(platform_revenue) / SUM(platform_revenue)",
    ],
)
def test_rejects_additional_arithmetic_around_sum_contract(
    expression: str,
) -> None:
    with pytest.raises(MetricContractError, match="公式"):
        validate_metric_contracts(
            ["platform_revenue"],
            f"SELECT {expression} AS platform_revenue FROM live_stream_hourly",
        )


def test_rejects_ratio_with_wrong_nullif_fallback() -> None:
    with pytest.raises(MetricContractError, match="公式"):
        validate_metric_contracts(
            ["pay_rate"],
            """
            SELECT
              SUM(payer_uv) / NULLIF(SUM(viewer_uv), 1) AS pay_rate
            FROM live_stream_hourly
            """,
        )


def test_rejects_formula_from_unused_cte_with_same_output_alias() -> None:
    with pytest.raises(MetricContractError, match="公式"):
        validate_metric_contracts(
            ["platform_revenue"],
            """
            WITH unused_correct AS (
              SELECT SUM(platform_revenue) AS value
              FROM live_stream_hourly
            ),
            used_wrong AS (
              SELECT SUM(platform_revenue) * 2 AS value
              FROM live_stream_hourly
            )
            SELECT value AS platform_revenue
            FROM used_wrong
            """,
        )


def test_rejects_output_metric_missing_from_declarations() -> None:
    with pytest.raises(MetricContractError, match="未声明"):
        validate_metric_contracts(
            ["platform_revenue"],
            """
            SELECT
              SUM(platform_revenue) AS platform_revenue,
              SUM(gift_gmv) AS gift_gmv
            FROM live_stream_hourly
            """,
        )


def test_rejects_unmapped_wrong_formula_for_additional_metric_output() -> None:
    with pytest.raises(MetricContractError, match="未声明"):
        validate_metric_contracts(
            ["platform_revenue"],
            """
            SELECT
              SUM(platform_revenue) AS platform_revenue,
              MAX(gift_gmv) AS gift_peak
            FROM live_stream_hourly
            """,
        )


def test_rejects_required_field_only_present_in_unrelated_subquery() -> None:
    with pytest.raises(MetricContractError, match="公式"):
        validate_metric_contracts(
            ["platform_revenue"],
            """
            SELECT 1 AS platform_revenue
            FROM live_stream_hourly
            WHERE EXISTS (
              SELECT MAX(platform_revenue) FROM live_stream_hourly
            )
            """,
        )


def test_explicit_output_mapping_validates_cte_lineage() -> None:
    definitions = validate_metric_contracts(
        ["platform_revenue"],
        """
        WITH totals AS (
          SELECT SUM(platform_revenue) AS total_revenue
          FROM live_stream_hourly
        )
        SELECT ROUND(total_revenue, 2) AS value FROM totals
        """,
        output_metric_map={"value": "platform_revenue"},
    )

    assert definitions[0]["metric"] == "platform_revenue"


def test_internal_dictionary_aliases_are_the_contract_aliases() -> None:
    assert METRIC_CONTRACTS["exposure_uv"].aliases == (
        "曝光人数",
        "推荐曝光",
        "曝光UV",
    )
    assert METRIC_CONTRACTS["viewer_uv"].aliases == (
        "观看人数",
        "进房人数",
        "观众UV",
    )
    assert METRIC_CONTRACTS["arppu"].aliases == (
        "ARPPU",
        "付费用户人均流水",
        "客单价",
    )
    assert METRIC_CONTRACTS["avg_watch_minutes"].aliases == (
        "平均观看时长",
        "人均观看时长",
        "停留时长",
    )


def test_question_parser_prefers_specific_metric_alias_over_nested_alias() -> None:
    assert validate_question_metrics(
        "本周新用户付费率是否下降？",
        ["new_pay_rate"],
    ) == ["new_pay_rate"]


def test_diagnosis_may_declare_reasonable_breakdown_metrics() -> None:
    assert validate_question_metrics(
        "为什么本周平台收入下降？",
        ["platform_revenue", "exposure_uv", "payer_uv", "pay_rate", "arppu"],
    ) == ["platform_revenue"]


def test_explains_known_metrics_from_fixed_contracts() -> None:
    answer = explain_metric_question("礼物流水和平台收入有什么区别？")
    assert "礼物流水" in answer
    assert "用户在直播间产生的礼物消费金额。" in answer
    assert "平台收入" in answer
    assert "平台从礼物流水中获得的收入。" in answer


def test_explains_metrics_in_business_language_with_formula_at_bottom() -> None:
    answer = explain_metric_question("付费率和 ARPPU 分别是什么意思？")

    assert "### 付费率" in answer
    assert "它帮助判断" in answer
    assert "### ARPPU" in answer
    assert "两者结合看" in answer
    assert "## 口径补充" in answer
    assert "公式：SUM(payer_uv) / NULLIF(SUM(viewer_uv), 0)" in answer
    assert answer.endswith("若仍不清楚数据指标口径或有歧义，可咨询数据负责人。")
    assert "负责人：" not in answer
    assert "版本：" not in answer
    assert "指标标识" not in answer


def test_explanation_does_not_add_nested_generic_metric() -> None:
    answer = explain_metric_question("新用户付费率和老用户付费率分别如何定义？")

    assert "### 新用户付费率" in answer
    assert "### 老用户付费率" in answer
    assert "### 付费率\n" not in answer


def test_asks_user_to_disambiguate_income() -> None:
    answer = explain_metric_question("最近7天收入是多少？")
    assert answer == "你说的“收入”是指“平台收入”，还是“礼物流水”？请确认后再查询。"


def test_unknown_metric_refers_to_data_owner() -> None:
    answer = explain_metric_question("请解释神秘价值指数")
    assert answer == "当前没有经过确认的指标口径，请联系数据负责人确认后再查询。"
