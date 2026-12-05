import os
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://test:test@localhost:5432/test",
)

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def mock_database_lifecycle(monkeypatch):
    async def no_op():
        return None

    monkeypatch.setattr("app.database.connect_db", no_op)
    monkeypatch.setattr("app.database.close_db", no_op)
    monkeypatch.setattr("app.main.reclassify_existing_products", no_op)


@pytest.fixture
def mock_database(monkeypatch):
    database = type(
        "MockDatabase",
        (),
        {
            "fetch": AsyncMock(return_value=[]),
            "fetchrow": AsyncMock(return_value=None),
            "fetchval": AsyncMock(return_value=0),
            "execute": AsyncMock(return_value="OK"),
        },
    )()
    for method in ("fetch", "fetchrow", "fetchval", "execute"):
        monkeypatch.setattr(f"app.database.{method}", getattr(database, method))
    return database
