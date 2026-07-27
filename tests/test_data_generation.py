from datetime import date
from pathlib import Path

import duckdb

from app.data_generation import generate_live_stream_rows, initialize_database

AS_OF_DATE = date(2026, 7, 20)


def test_generation_is_deterministic() -> None:
    first = generate_live_stream_rows(as_of_date=AS_OF_DATE, seed=42)
    second = generate_live_stream_rows(as_of_date=AS_OF_DATE, seed=42)

    assert first == second


def test_generation_has_expected_grain_and_fields() -> None:
    rows = generate_live_stream_rows(as_of_date=AS_OF_DATE, seed=42)

    assert len(rows) == 28 * 6 * 6
    assert len({row["stat_date"] for row in rows}) == 28
    assert {
        "stat_date",
        "hour",
        "anchor_id",
        "anchor_name",
        "guild_name",
        "game_category",
        "is_campaign",
        "exposure_uv",
        "viewer_uv",
        "payer_uv",
        "new_viewer_uv",
        "returning_viewer_uv",
        "new_payer_uv",
        "returning_payer_uv",
        "watch_minutes",
        "gift_gmv",
        "platform_revenue",
    } <= rows[0].keys()


def test_latest_week_contains_explainable_revenue_drop() -> None:
    rows = generate_live_stream_rows(as_of_date=AS_OF_DATE, seed=42)
    latest_start = AS_OF_DATE.replace(day=14)
    previous_start = AS_OF_DATE.replace(day=7)

    latest = sum(
        row["platform_revenue"] for row in rows if latest_start <= row["stat_date"] <= AS_OF_DATE
    )
    previous = sum(
        row["platform_revenue"]
        for row in rows
        if previous_start <= row["stat_date"] < latest_start
    )

    assert latest < previous * 0.9


def test_latest_week_contains_anchor_and_prime_time_anomalies() -> None:
    rows = generate_live_stream_rows(as_of_date=AS_OF_DATE, seed=42)
    latest_start = date(2026, 7, 14)
    previous_start = date(2026, 7, 7)

    def total(metric: str, *, latest: bool, anchor_id: str | None = None) -> float:
        selected = []
        for row in rows:
            in_period = (
                latest_start <= row["stat_date"] <= AS_OF_DATE
                if latest
                else previous_start <= row["stat_date"] < latest_start
            )
            if in_period and (anchor_id is None or row["anchor_id"] == anchor_id):
                selected.append(row[metric])
        return sum(selected)

    assert total("platform_revenue", latest=True, anchor_id="A001") < (
        total("platform_revenue", latest=False, anchor_id="A001") * 0.35
    )

    latest_prime_exposure = sum(
        row["exposure_uv"]
        for row in rows
        if latest_start <= row["stat_date"] <= AS_OF_DATE and row["hour"] in {20, 21, 22}
    )
    previous_prime_exposure = sum(
        row["exposure_uv"]
        for row in rows
        if previous_start <= row["stat_date"] < latest_start and row["hour"] in {20, 21, 22}
    )
    assert latest_prime_exposure < previous_prime_exposure * 0.9


def test_initialize_database_creates_queryable_table(tmp_path: Path) -> None:
    database_path = tmp_path / "chatbi.duckdb"

    row_count = initialize_database(database_path, as_of_date=AS_OF_DATE, seed=42)

    with duckdb.connect(str(database_path), read_only=True) as connection:
        actual_count = connection.execute("SELECT COUNT(*) FROM live_stream_hourly").fetchone()[0]
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info('live_stream_hourly')").fetchall()
        }
    assert row_count == 28 * 6 * 6
    assert actual_count == row_count
    assert {"stat_date", "anchor_name", "platform_revenue"} <= columns
