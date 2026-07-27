from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path("data/chatbi.duckdb")
    api_key: str = "change-me-before-demo"
    charts_dir: Path = Path("charts")
    public_base_url: str = "http://127.0.0.1:8000"
    max_rows: int = 500
    query_timeout_seconds: float = 5.0

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            database_path=Path(os.getenv("CHATBI_DATABASE_PATH", "data/chatbi.duckdb")),
            api_key=os.getenv("CHATBI_API_KEY", "change-me-before-demo"),
            charts_dir=Path(os.getenv("CHATBI_CHARTS_DIR", "charts")),
            public_base_url=os.getenv("CHATBI_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip(
                "/"
            ),
            max_rows=int(os.getenv("CHATBI_MAX_ROWS", "500")),
            query_timeout_seconds=float(os.getenv("CHATBI_QUERY_TIMEOUT_SECONDS", "5")),
        )

