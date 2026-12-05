import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def mock_supabase(monkeypatch):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.data = []
    mock_response.count = 0

    mock_table = MagicMock()
    for method in [
        "select",
        "insert",
        "update",
        "delete",
        "eq",
        "neq",
        "gt",
        "gte",
        "lt",
        "lte",
        "ilike",
        "or_",
        "order",
        "limit",
        "range",
    ]:
        getattr(mock_table, method).return_value = mock_table
    mock_table.execute = MagicMock(return_value=mock_response)

    mock_client.table.return_value = mock_table
    mock_client.rpc.return_value = mock_table

    monkeypatch.setattr("app.database.supabase", mock_client)

    async def async_execute(query_builder):
        return mock_response

    monkeypatch.setattr("app.database.supabase_execute", async_execute)
    return mock_client
