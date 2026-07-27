from pathlib import Path

import pytest

from app.query_engine import DuckDBQueryEngine, QueryExecutionError
from app.sql_security import SQLSecurityError


def test_engine_can_validate_then_execute(database_path: Path) -> None:
    engine = DuckDBQueryEngine(
        database_path,
        allowed_tables={"live_stream_hourly"},
    )

    validated = engine.validate(
        "SELECT SUM(platform_revenue) AS revenue FROM live_stream_hourly"
    )
    result = engine.execute_validated(validated)

    assert result.row_count == 1
    assert "LIMIT 500" in result.sql


def test_engine_executes_validated_readonly_query(database_path: Path) -> None:
    engine = DuckDBQueryEngine(
        database_path,
        allowed_tables={"live_stream_hourly"},
        max_rows=500,
        timeout_seconds=5,
    )

    result = engine.execute(
        """
        SELECT stat_date, ROUND(SUM(platform_revenue), 2) AS revenue
        FROM live_stream_hourly
        GROUP BY stat_date
        ORDER BY stat_date
        """
    )

    assert result.row_count == 28
    assert result.columns == ["stat_date", "revenue"]
    assert result.rows[0]["stat_date"] == "2026-06-23"
    assert result.sql.endswith("LIMIT 500")
    assert result.elapsed_ms >= 0


def test_engine_rejects_unsafe_sql_before_database_execution(database_path: Path) -> None:
    engine = DuckDBQueryEngine(database_path, allowed_tables={"live_stream_hourly"})

    with pytest.raises(SQLSecurityError):
        engine.execute("DELETE FROM live_stream_hourly")


def test_engine_wraps_database_errors(database_path: Path) -> None:
    engine = DuckDBQueryEngine(database_path, allowed_tables={"live_stream_hourly"})

    with pytest.raises(QueryExecutionError, match="查询执行失败"):
        engine.execute("SELECT missing_field FROM live_stream_hourly")
