import sys
from pathlib import Path

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import database


@pytest.fixture
def isolated_database(monkeypatch, tmp_path):
    database_path = tmp_path / "agent_excel_test.db"
    monkeypatch.setenv(
        "DATABASE_URL",
        f"sqlite+pysqlite:///{database_path.as_posix()}",
    )
    database.reset_database_state()
    yield database_path
    database.reset_database_state()
