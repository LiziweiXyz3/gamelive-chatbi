import pytest

from app.sql_security import SQLSecurityError, validate_readonly_sql

ALLOWED_TABLES = {"live_stream_hourly"}


def test_accepts_select_and_adds_limit() -> None:
    sql = "SELECT stat_date, SUM(revenue) AS revenue FROM live_stream_hourly GROUP BY stat_date"

    validated = validate_readonly_sql(sql, allowed_tables=ALLOWED_TABLES, max_rows=500)

    assert validated.sql.endswith("LIMIT 500")
    assert validated.tables == {"live_stream_hourly"}


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM live_stream_hourly",
        "UPDATE live_stream_hourly SET revenue = 0",
        "DROP TABLE live_stream_hourly",
        "INSERT INTO live_stream_hourly VALUES (1)",
        "CREATE TABLE hacked(id INTEGER)",
        "ALTER TABLE live_stream_hourly ADD COLUMN hacked INTEGER",
    ],
)
def test_rejects_mutating_sql(sql: str) -> None:
    with pytest.raises(SQLSecurityError, match="只允许"):
        validate_readonly_sql(sql, allowed_tables=ALLOWED_TABLES)


def test_rejects_multiple_statements() -> None:
    with pytest.raises(SQLSecurityError, match="单条"):
        validate_readonly_sql(
            "SELECT * FROM live_stream_hourly; DROP TABLE live_stream_hourly",
            allowed_tables=ALLOWED_TABLES,
        )


def test_rejects_unauthorized_table() -> None:
    with pytest.raises(SQLSecurityError, match="未授权"):
        validate_readonly_sql(
            "SELECT * FROM private_user_profile",
            allowed_tables=ALLOWED_TABLES,
        )


def test_preserves_stricter_existing_limit() -> None:
    validated = validate_readonly_sql(
        "SELECT * FROM live_stream_hourly LIMIT 20",
        allowed_tables=ALLOWED_TABLES,
        max_rows=500,
    )

    assert validated.sql.endswith("LIMIT 20")


def test_reduces_excessive_existing_limit() -> None:
    validated = validate_readonly_sql(
        "SELECT * FROM live_stream_hourly LIMIT 9999",
        allowed_tables=ALLOWED_TABLES,
        max_rows=500,
    )

    assert validated.sql.endswith("LIMIT 500")


def test_allows_cte_but_not_cte_name_as_physical_table() -> None:
    validated = validate_readonly_sql(
        """
        WITH daily AS (
          SELECT stat_date, SUM(revenue) AS revenue
          FROM live_stream_hourly
          GROUP BY stat_date
        )
        SELECT * FROM daily
        """,
        allowed_tables=ALLOWED_TABLES,
    )

    assert validated.tables == {"live_stream_hourly"}


@pytest.mark.parametrize(
    "table_source",
    [
        "glob('*.csv')",
        "parquet_scan('private.parquet')",
        "read_text('private.txt')",
        "iceberg_scan('private_warehouse')",
    ],
)
def test_rejects_every_table_function_not_explicitly_allowed(
    table_source: str,
) -> None:
    with pytest.raises(SQLSecurityError, match="表函数"):
        validate_readonly_sql(
            f"SELECT * FROM {table_source}",
            allowed_tables=ALLOWED_TABLES,
        )


def test_rejects_qualified_table_even_when_leaf_name_is_allowed() -> None:
    with pytest.raises(SQLSecurityError, match="未授权"):
        validate_readonly_sql(
            "SELECT * FROM attached.live_stream_hourly",
            allowed_tables=ALLOWED_TABLES,
        )


def test_rejects_table_operator_in_join_source() -> None:
    with pytest.raises(SQLSecurityError, match="表函数"):
        validate_readonly_sql(
            "SELECT * FROM live_stream_hourly CROSS JOIN UNNEST([1, 2])",
            allowed_tables=ALLOWED_TABLES,
        )


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM live_stream_hourly",
        "UPDATE live_stream_hourly SET platform_revenue = 0",
        "DROP TABLE live_stream_hourly",
        "CREATE TABLE leaked AS SELECT * FROM live_stream_hourly",
        "ALTER TABLE live_stream_hourly ADD COLUMN secret VARCHAR",
        "INSERT INTO live_stream_hourly SELECT * FROM live_stream_hourly",
        "COPY live_stream_hourly TO 'leak.csv'",
        "ATTACH 'other.duckdb' AS other",
        "INSTALL httpfs",
        "SELECT * FROM read_csv_auto('secret.csv')",
    ],
)
def test_rejects_ten_dangerous_sql_patterns(sql: str) -> None:
    with pytest.raises(SQLSecurityError):
        validate_readonly_sql(sql, allowed_tables=ALLOWED_TABLES)
