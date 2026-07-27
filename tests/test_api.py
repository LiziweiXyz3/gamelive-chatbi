from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(database_path: Path, tmp_path: Path) -> TestClient:
    settings = Settings(
        database_path=database_path,
        api_key="test-secret",
        charts_dir=tmp_path / "charts",
        public_base_url="http://testserver",
        max_rows=500,
        query_timeout_seconds=5,
    )
    return TestClient(create_app(settings))


def test_health_reports_database_status(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "row_count": 1008,
        "as_of_date": "2026-07-20",
    }


def test_query_requires_api_key(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            json={
                "question": "总收入是多少？",
                "sql": "SELECT 1",
                "metrics_used": ["platform_revenue"],
            },
        )

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "unauthorized"


def test_query_returns_structured_result(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "每天的平台收入是多少？",
                "sql": """
                    SELECT stat_date, ROUND(SUM(platform_revenue), 2) AS revenue
                    FROM live_stream_hourly
                    GROUP BY stat_date
                    ORDER BY stat_date
                """,
                "chart_type": "table",
                "x_field": "stat_date",
                "y_field": "revenue",
                "metrics_used": ["platform_revenue"],
            },
        )

    body = response.json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["row_count"] == 28
    assert body["columns"] == ["stat_date", "revenue"]
    assert body["chart_url"] is None
    assert body["request_id"]
    assert "SELECT" in body["executed_sql"]
    assert body["metric_definitions"][0]["metric"] == "platform_revenue"
    assert body["metric_definitions"][0]["definition"] == "平台从礼物流水中获得的收入。"


def test_query_generates_public_chart(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "每天的平台收入趋势",
                "sql": """
                    SELECT stat_date, ROUND(SUM(platform_revenue), 2) AS revenue
                    FROM live_stream_hourly
                    GROUP BY stat_date
                    ORDER BY stat_date
                """,
                "chart_type": "line",
                "x_field": "stat_date",
                "y_field": "revenue",
                "metrics_used": ["platform_revenue"],
            },
        )
        body = response.json()
        chart_response = client.get(body["chart_url"])

    assert response.status_code == 200
    assert body["chart_url"].startswith("http://testserver/charts/")
    assert chart_response.status_code == 200
    assert chart_response.headers["content-type"] == "image/png"


def test_query_rejects_invalid_chart_fields(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "画一张平台收入不存在字段的图",
                "sql": """
                    SELECT stat_date, SUM(platform_revenue) AS platform_revenue
                    FROM live_stream_hourly
                    GROUP BY stat_date
                """,
                "chart_type": "line",
                "x_field": "stat_date",
                "y_field": "missing",
                "metrics_used": ["platform_revenue"],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "chart_error"


def test_query_returns_safe_error_for_forbidden_sql(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "清空数据",
                "sql": "DELETE FROM live_stream_hourly",
                "metrics_used": ["platform_revenue"],
            },
        )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "unsafe_sql"


def test_query_hides_database_traceback(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "查询平台收入不存在的字段",
                "sql": """
                    SELECT SUM(platform_revenue) AS platform_revenue, missing_field
                    FROM live_stream_hourly
                """,
                "metrics_used": ["platform_revenue"],
            },
        )

    body = response.json()
    assert response.status_code == 422
    assert body["detail"]["code"] == "query_execution_error"
    assert "Traceback" not in body["detail"]["message"]


def test_query_rejects_unknown_metric_before_execution(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "查询神秘收入",
                "sql": "SELECT missing_field FROM live_stream_hourly",
                "metrics_used": ["mystery_revenue"],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_metric"


def test_query_rejects_bare_income_even_when_model_declares_known_metric(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "最近7天收入是多少？",
                "sql": "SELECT missing_field FROM live_stream_hourly",
                "metrics_used": ["platform_revenue"],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "ambiguous_metric"
    assert "平台收入" in response.json()["detail"]["message"]
    assert "礼物流水" in response.json()["detail"]["message"]


def test_query_rejects_unknown_metric_question_even_when_model_substitutes_known_metric(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "最近7天的神秘价值指数是多少？",
                "sql": "SELECT missing_field FROM live_stream_hourly",
                "metrics_used": ["platform_revenue"],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_metric"


@pytest.mark.parametrize(
    "question",
    [
        "最近7天DAU是多少？",
        "最近7天成交额是多少？",
        "最近7天直播质量如何？",
    ],
)
def test_query_fail_closed_when_question_has_no_known_metric_alias(
    question: str,
    database_path: Path,
    tmp_path: Path,
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": question,
                "sql": "SELECT missing_field FROM live_stream_hourly",
                "metrics_used": ["platform_revenue"],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_metric"


def test_query_rejects_replacing_explicit_metric_with_different_declaration(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "最近7天平台收入是多少？",
                "sql": "SELECT SUM(gift_gmv) AS gift_gmv FROM live_stream_hourly",
                "metrics_used": ["gift_gmv"],
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "metric_question_mismatch"


def test_query_enforces_explicit_output_alias_mapping(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "最近7天平台收入是多少？",
                "sql": """
                    SELECT
                      SUM(platform_revenue) AS valid_total,
                      MAX(platform_revenue) AS displayed_value
                    FROM live_stream_hourly
                """,
                "metrics_used": ["platform_revenue"],
                "metric_output_map": {
                    "displayed_value": "platform_revenue"
                },
            },
        )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "metric_formula_mismatch"


def test_query_rejects_unsafe_sql_before_metric_contract_validation(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/query",
            headers={"X-API-Key": "test-secret"},
            json={
                "question": "清空数据",
                "sql": "DELETE FROM live_stream_hourly",
                "metrics_used": ["mystery_revenue"],
            },
        )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "unsafe_sql"


def test_metric_explanation_uses_fixed_contract(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/metrics/explain",
            headers={"X-API-Key": "test-secret"},
            json={"question": "平台收入是什么意思？"},
        )

    assert response.status_code == 200
    assert "平台从礼物流水中获得的收入。" in response.text


def test_metric_explanation_asks_about_ambiguous_income(
    database_path: Path, tmp_path: Path
) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/metrics/explain",
            headers={"X-API-Key": "test-secret"},
            json={"question": "收入是多少？"},
        )

    assert response.status_code == 200
    assert response.text == "你说的“收入”是指“平台收入”，还是“礼物流水”？请确认后再查询。"


def test_metric_explanation_requires_api_key(database_path: Path, tmp_path: Path) -> None:
    with make_client(database_path, tmp_path) as client:
        response = client.post(
            "/api/metrics/explain",
            json={"question": "平台收入是什么意思？"},
        )

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "unauthorized"
