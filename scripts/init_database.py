from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from app.data_generation import initialize_database


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化游戏直播 ChatBI 演示数据库")
    parser.add_argument("--database", type=Path, default=Path("data/chatbi.duckdb"))
    parser.add_argument(
        "--as-of-date",
        type=date.fromisoformat,
        default=date(2026, 7, 20),
        help="数据截止日，格式为 YYYY-MM-DD；默认 2026-07-20 以保证演示结果可复现",
    )
    parser.add_argument("--seed", type=int, default=20260723)
    args = parser.parse_args()

    row_count = initialize_database(
        args.database,
        as_of_date=args.as_of_date,
        seed=args.seed,
    )
    print(
        f"数据库初始化完成：{args.database.resolve()}，"
        f"截止日期 {args.as_of_date.isoformat()}，共 {row_count} 行。"
    )


if __name__ == "__main__":
    main()
