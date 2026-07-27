from __future__ import annotations

import secrets
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.charting import ChartError, generate_chart
from app.config import Settings
from app.metric_contracts import (
    MetricContractError,
    explain_metric_question,
    validate_metric_contracts,
    validate_question_metrics,
)
from app.query_engine import DuckDBQueryEngine, QueryExecutionError, QueryTimeoutError
from app.sql_security import SQLSecurityError


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    sql: str = Field(min_length=1, max_length=20_000)
    metrics_used: list[str] = Field(min_length=1, max_length=12)
    metric_output_map: dict[str, str | list[str]] = Field(default_factory=dict)
    chart_type: Literal["table", "line", "bar", "pie"] = "table"
    x_field: str | None = None
    y_field: str | None = None
    series_field: str | None = None


class QueryResponse(BaseModel):
    success: bool
    request_id: str
    columns: list[str]
    rows: list[dict]
    row_count: int
    executed_sql: str
    elapsed_ms: float
    chart_url: str | None
    metric_definitions: list[dict]


class MetricQuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings.from_env()
    resolved.charts_dir.mkdir(parents=True, exist_ok=True)
    engine = DuckDBQueryEngine(
        resolved.database_path,
        allowed_tables={"live_stream_hourly"},
        max_rows=resolved.max_rows,
        timeout_seconds=resolved.query_timeout_seconds,
    )

    application = FastAPI(
        title="游戏直播 SQL 案例 RAG ChatBI API",
        version="0.1.0",
        description="为Dify提供只读SQL查询和图表生成能力。",
    )
    application.mount("/charts", StaticFiles(directory=resolved.charts_dir), name="charts")

    def require_api_key(x_api_key: str | None) -> None:
        if not x_api_key or not secrets.compare_digest(x_api_key, resolved.api_key):
            raise HTTPException(
                status_code=401,
                detail={"code": "unauthorized", "message": "API密钥无效"},
            )

    @application.get("/api/health")
    def health() -> dict:
        try:
            details = engine.health()
        except QueryExecutionError as exc:
            raise HTTPException(
                status_code=503,
                detail={"code": "database_unavailable", "message": str(exc)},
            ) from exc
        return {"status": "ok", "database": "ok", **details}

    @application.post("/api/metrics/explain", response_class=PlainTextResponse)
    def explain_metric(
        payload: MetricQuestionRequest,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> str:
        require_api_key(x_api_key)
        return explain_metric_question(payload.question)

    @application.post("/api/query", response_model=QueryResponse)
    def query(
        payload: QueryRequest,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> QueryResponse:
        require_api_key(x_api_key)

        request_id = uuid4().hex
        try:
            validated_sql = engine.validate(payload.sql)
            validate_question_metrics(payload.question, payload.metrics_used)
            metric_definitions = validate_metric_contracts(
                payload.metrics_used,
                validated_sql.sql,
                output_metric_map=payload.metric_output_map,
            )
            result = engine.execute_validated(validated_sql)
        except MetricContractError as exc:
            raise HTTPException(
                status_code=422,
                detail={"code": exc.code, "message": str(exc)},
            ) from exc
        except SQLSecurityError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "unsafe_sql", "message": str(exc)},
            ) from exc
        except QueryTimeoutError as exc:
            raise HTTPException(
                status_code=504,
                detail={"code": "query_timeout", "message": str(exc)},
            ) from exc
        except QueryExecutionError as exc:
            raise HTTPException(
                status_code=422,
                detail={"code": "query_execution_error", "message": str(exc)},
            ) from exc

        chart_url = None
        if payload.chart_type != "table":
            if not payload.x_field or not payload.y_field:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "chart_error",
                        "message": "非表格图表必须指定x_field和y_field",
                    },
                )
            try:
                chart_path = generate_chart(
                    rows=result.rows,
                    chart_type=payload.chart_type,
                    x_field=payload.x_field,
                    y_field=payload.y_field,
                    series_field=payload.series_field,
                    output_path=resolved.charts_dir / f"{request_id}.png",
                    title=payload.question,
                )
            except ChartError as exc:
                raise HTTPException(
                    status_code=422,
                    detail={"code": "chart_error", "message": str(exc)},
                ) from exc
            chart_url = f"{resolved.public_base_url}/charts/{chart_path.name}"

        return QueryResponse(
            success=True,
            request_id=request_id,
            columns=result.columns,
            rows=result.rows,
            row_count=result.row_count,
            executed_sql=result.sql,
            elapsed_ms=result.elapsed_ms,
            chart_url=chart_url,
            metric_definitions=metric_definitions,
        )

    return application


app = create_app()
