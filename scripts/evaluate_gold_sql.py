from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.metric_contracts import validate_metric_contracts
from app.query_engine import DuckDBQueryEngine
from app.rag_assets import extract_standard_sql, load_rag_chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="验证 20 条标准 SQL 能否安全执行")
    parser.add_argument("--database", type=Path, default=Path("data/chatbi.duckdb"))
    parser.add_argument(
        "--examples",
        type=Path,
        default=Path("knowledge/sql_examples.md"),
    )
    args = parser.parse_args()

    engine = DuckDBQueryEngine(
        args.database,
        allowed_tables={"live_stream_hourly"},
        max_rows=500,
        timeout_seconds=5,
    )
    chunks = load_rag_chunks(args.examples, prefix="SQL")
    details = []
    for chunk in chunks:
        try:
            sql = extract_standard_sql(chunk)
            validate_metric_contracts(
                chunk.metadata["metrics"],
                sql,
                output_metric_map=chunk.metadata.get("metric_output_map", {}),
            )
            result = engine.execute(sql)
            details.append(
                {
                    "id": chunk.chunk_id,
                    "status": "passed",
                    "row_count": result.row_count,
                    "elapsed_ms": result.elapsed_ms,
                }
            )
        # The CLI intentionally reports every unexpected example failure together.
        except Exception as exc:  # noqa: BLE001
            details.append(
                {
                    "id": chunk.chunk_id,
                    "status": "failed",
                    "error": str(exc),
                }
            )

    passed = sum(item["status"] == "passed" for item in details)
    report = {
        "total": len(details),
        "passed": passed,
        "failed": len(details) - passed,
        "execution_accuracy": round(passed / len(details), 4) if details else 0,
        "details": details,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
