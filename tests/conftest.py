from datetime import date
from pathlib import Path

import pytest

from app.data_generation import initialize_database


@pytest.fixture(scope="session")
def database_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("database") / "chatbi.duckdb"
    initialize_database(path, as_of_date=date(2026, 7, 20), seed=42)
    return path
