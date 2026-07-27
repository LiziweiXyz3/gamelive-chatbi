from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from app.sql_security import ValidatedSQL, validate_readonly_sql


class QueryExecutionError(RuntimeError):
    """DuckDB无法执行已通过安全校验的查询。"""


class QueryTimeoutError(QueryExecutionError):
    """查询超过允许的执行时长。"""


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    sql: str
    elapsed_ms: float


class DuckDBQueryEngine:
    def __init__(
        self,
        database_path: str | Path,
        *,
        allowed_tables: set[str],
        max_rows: int = 500,
        timeout_seconds: float = 5,
    ) -> None:
        self.database_path = Path(database_path)
        self.allowed_tables = allowed_tables
        self.max_rows = max_rows
        self.timeout_seconds = timeout_seconds

    def execute(self, sql: str) -> QueryResult:
        return self.execute_validated(self.validate(sql))

    def validate(self, sql: str) -> ValidatedSQL:
        return validate_readonly_sql(
            sql,
            allowed_tables=self.allowed_tables,
            max_rows=self.max_rows,
        )

    def execute_validated(self, validated: ValidatedSQL) -> QueryResult:
        if not self.database_path.exists():
            raise QueryExecutionError("查询执行失败：数据库尚未初始化")

        connection = duckdb.connect(str(self.database_path), read_only=True)
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="duckdb-query")
        started = time.perf_counter()

        def run_query() -> tuple[list[str], list[tuple[Any, ...]]]:
            cursor = connection.execute(validated.sql)
            columns = [description[0] for description in cursor.description]
            return columns, cursor.fetchall()

        future = executor.submit(run_query)
        try:
            columns, raw_rows = future.result(timeout=self.timeout_seconds)
        except FutureTimeoutError as exc:
            connection.interrupt()
            future.cancel()
            raise QueryTimeoutError(
                f"查询超过{self.timeout_seconds:g}秒，已中止"
            ) from exc
        except duckdb.Error as exc:
            raise QueryExecutionError("查询执行失败，请检查字段、聚合方式和筛选条件") from exc
        finally:
            executor.shutdown(wait=True, cancel_futures=True)
            connection.close()

        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        rows = [
            {column: _json_value(value) for column, value in zip(columns, raw_row, strict=True)}
            for raw_row in raw_rows
        ]
        return QueryResult(
            columns=columns,
            rows=rows,
            row_count=len(rows),
            sql=validated.sql,
            elapsed_ms=elapsed_ms,
        )

    def health(self) -> dict[str, Any]:
        if not self.database_path.exists():
            raise QueryExecutionError("数据库尚未初始化")
        try:
            with duckdb.connect(str(self.database_path), read_only=True) as connection:
                row_count = connection.execute(
                    "SELECT COUNT(*) FROM live_stream_hourly"
                ).fetchone()[0]
                as_of_date = connection.execute(
                    "SELECT as_of_date FROM dataset_metadata LIMIT 1"
                ).fetchone()[0]
        except duckdb.Error as exc:
            raise QueryExecutionError("数据库健康检查失败") from exc
        return {
            "row_count": int(row_count),
            "as_of_date": _json_value(as_of_date),
        }


def _json_value(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value
