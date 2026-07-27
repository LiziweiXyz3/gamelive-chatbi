from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


class SQLSecurityError(ValueError):
    """SQL 未通过只读安全校验。"""


@dataclass(frozen=True)
class ValidatedSQL:
    sql: str
    tables: set[str]


def validate_readonly_sql(
    sql: str,
    *,
    allowed_tables: set[str],
    max_rows: int = 500,
) -> ValidatedSQL:
    if not sql or not sql.strip():
        raise SQLSecurityError("SQL不能为空")
    if max_rows <= 0:
        raise ValueError("max_rows必须大于0")

    try:
        statements = [item for item in sqlglot.parse(sql, read="duckdb") if item is not None]
    except ParseError as exc:
        raise SQLSecurityError(f"SQL解析失败：{exc}") from exc

    if len(statements) != 1:
        raise SQLSecurityError("每次只允许执行单条SQL")

    statement = statements[0]
    if not isinstance(statement, exp.Query):
        raise SQLSecurityError("只允许SELECT或WITH只读查询")

    prohibited_types = tuple(
        expression_type
        for name in (
            "Alter",
            "Command",
            "Copy",
            "Create",
            "Delete",
            "Drop",
            "Insert",
            "LoadData",
            "Merge",
            "Transaction",
            "Update",
        )
        if (expression_type := getattr(exp, name, None)) is not None
    )
    if any(isinstance(node, prohibited_types) for node in statement.walk()):
        raise SQLSecurityError("只允许SELECT或WITH只读查询")

    cte_names = {
        cte.alias_or_name.lower()
        for cte in statement.find_all(exp.CTE)
        if cte.alias_or_name
    }
    normalized_allowed = {table.lower() for table in allowed_tables}
    physical_tables: set[str] = set()
    unauthorized: set[str] = set()
    for table in statement.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            function_name = getattr(table.this, "name", "") or type(table.this).__name__
            raise SQLSecurityError(
                f"只允许查询授权表和查询自身CTE，禁止调用表函数：{function_name}"
            )

        table_name = table.name.lower()
        if table_name in cte_names:
            continue
        if table.catalog or table.db:
            unauthorized.add(table.sql(dialect="duckdb"))
            continue
        physical_tables.add(table_name)
        if table_name not in normalized_allowed:
            unauthorized.add(table_name)

    relation_sources = [
        source
        for relation_type in (exp.From, exp.Join)
        for source in statement.find_all(relation_type)
    ]
    if any(isinstance(source.this, exp.Unnest) for source in relation_sources):
        raise SQLSecurityError("只允许查询授权表和查询自身CTE，禁止调用表函数：UNNEST")

    if unauthorized:
        names = "、".join(sorted(unauthorized))
        raise SQLSecurityError(f"SQL访问了未授权数据表：{names}")

    existing_limit = statement.args.get("limit")
    limit_value = _literal_limit(existing_limit)
    if limit_value is None or limit_value > max_rows:
        statement.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))

    return ValidatedSQL(
        sql=statement.sql(dialect="duckdb"),
        tables=physical_tables,
    )


def _literal_limit(limit: exp.Limit | None) -> int | None:
    if limit is None:
        return None
    expression = limit.expression
    if not isinstance(expression, exp.Literal) or not expression.is_int:
        return None
    try:
        value = int(expression.this)
    except (TypeError, ValueError):
        return None
    return max(value, 0)
