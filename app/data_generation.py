from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import duckdb

ANCHORS = (
    ("A001", "星河", "逐梦公会", "王者荣耀", 5_200, 0.34),
    ("A002", "烈火", "逐梦公会", "王者荣耀", 3_700, 0.31),
    ("A003", "小鹿", "极光公会", "和平精英", 3_400, 0.30),
    ("A004", "北辰", "极光公会", "和平精英", 3_000, 0.29),
    ("A005", "阿尔法", "星耀公会", "英雄联盟", 2_800, 0.28),
    ("A006", "七喜", "星耀公会", "英雄联盟", 2_400, 0.27),
)

HOUR_MULTIPLIERS = {
    18: 0.65,
    19: 0.85,
    20: 1.15,
    21: 1.35,
    22: 1.20,
    23: 0.80,
}

TABLE_COLUMNS = (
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
)


def generate_live_stream_rows(
    *,
    as_of_date: date,
    seed: int = 20260723,
    days: int = 28,
) -> list[dict[str, Any]]:
    """生成带有可解释经营异常的小时级游戏直播仿真数据。"""
    if days < 14:
        raise ValueError("days至少为14，才能进行周环比分析")

    rng = random.Random(seed)
    start_date = as_of_date - timedelta(days=days - 1)
    latest_week_start = as_of_date - timedelta(days=6)
    rows: list[dict[str, Any]] = []

    for day_offset in range(days):
        stat_date = start_date + timedelta(days=day_offset)
        weekend_factor = 1.08 if stat_date.weekday() >= 5 else 1.0
        is_campaign = stat_date.weekday() == 5 and stat_date < latest_week_start
        campaign_factor = 1.12 if is_campaign else 1.0

        for anchor_id, anchor_name, guild_name, game_category, base_exposure, enter_rate in ANCHORS:
            for hour, hour_factor in HOUR_MULTIPLIERS.items():
                noise = rng.uniform(0.95, 1.05)
                exposure_factor = weekend_factor * campaign_factor * hour_factor * noise

                if stat_date >= latest_week_start and hour in {20, 21, 22}:
                    exposure_factor *= 0.78
                if stat_date >= latest_week_start and anchor_id == "A001":
                    exposure_factor *= 0.16

                exposure_uv = max(0, round(base_exposure * exposure_factor))
                viewer_uv = max(0, round(exposure_uv * enter_rate * rng.uniform(0.97, 1.03)))
                new_viewer_uv = round(viewer_uv * rng.uniform(0.38, 0.44))
                returning_viewer_uv = viewer_uv - new_viewer_uv

                new_pay_rate = 0.030
                returning_pay_rate = 0.072
                if stat_date >= latest_week_start and game_category == "和平精英":
                    new_pay_rate *= 0.62

                new_payer_uv = round(new_viewer_uv * new_pay_rate)
                returning_payer_uv = round(returning_viewer_uv * returning_pay_rate)
                payer_uv = new_payer_uv + returning_payer_uv

                avg_watch_minutes = rng.uniform(24, 33)
                watch_minutes = round(viewer_uv * avg_watch_minutes, 2)
                arppu = rng.uniform(50, 62)
                gift_gmv = round(payer_uv * arppu, 2)
                platform_revenue = round(gift_gmv * 0.52, 2)

                rows.append(
                    {
                        "stat_date": stat_date,
                        "hour": hour,
                        "anchor_id": anchor_id,
                        "anchor_name": anchor_name,
                        "guild_name": guild_name,
                        "game_category": game_category,
                        "is_campaign": is_campaign,
                        "exposure_uv": exposure_uv,
                        "viewer_uv": viewer_uv,
                        "payer_uv": payer_uv,
                        "new_viewer_uv": new_viewer_uv,
                        "returning_viewer_uv": returning_viewer_uv,
                        "new_payer_uv": new_payer_uv,
                        "returning_payer_uv": returning_payer_uv,
                        "watch_minutes": watch_minutes,
                        "gift_gmv": gift_gmv,
                        "platform_revenue": platform_revenue,
                    }
                )

    return rows


def initialize_database(
    database_path: str | Path,
    *,
    as_of_date: date,
    seed: int = 20260723,
) -> int:
    """初始化DuckDB并返回插入的事实表行数。"""
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = generate_live_stream_rows(as_of_date=as_of_date, seed=seed)

    with duckdb.connect(str(path)) as connection:
        connection.execute(
            """
            CREATE OR REPLACE TABLE live_stream_hourly (
                stat_date DATE NOT NULL,
                hour INTEGER NOT NULL,
                anchor_id VARCHAR NOT NULL,
                anchor_name VARCHAR NOT NULL,
                guild_name VARCHAR NOT NULL,
                game_category VARCHAR NOT NULL,
                is_campaign BOOLEAN NOT NULL,
                exposure_uv INTEGER NOT NULL,
                viewer_uv INTEGER NOT NULL,
                payer_uv INTEGER NOT NULL,
                new_viewer_uv INTEGER NOT NULL,
                returning_viewer_uv INTEGER NOT NULL,
                new_payer_uv INTEGER NOT NULL,
                returning_payer_uv INTEGER NOT NULL,
                watch_minutes DOUBLE NOT NULL,
                gift_gmv DOUBLE NOT NULL,
                platform_revenue DOUBLE NOT NULL
            )
            """
        )
        placeholders = ", ".join("?" for _ in TABLE_COLUMNS)
        connection.executemany(
            f"INSERT INTO live_stream_hourly VALUES ({placeholders})",
            [tuple(row[column] for column in TABLE_COLUMNS) for row in rows],
        )
        connection.execute(
            """
            CREATE OR REPLACE TABLE dataset_metadata AS
            SELECT ?::DATE AS as_of_date, ?::INTEGER AS row_count
            """,
            [as_of_date, len(rows)],
        )

    return len(rows)
