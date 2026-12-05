import pytest
from unittest.mock import MagicMock
import datetime
import scheduler


@pytest.fixture
def mock_scheduler_deps(monkeypatch):
    mock_response = MagicMock()
    mock_response.data = []
    mock_response.count = 0

    mock_table = MagicMock()
    for method in [
        "select",
        "insert",
        "update",
        "eq",
        "order",
        "limit",
        "range",
        "ilike",
        "or_",
        "gte",
        "lte",
    ]:
        getattr(mock_table, method).return_value = mock_table
    mock_table.execute = MagicMock(return_value=mock_response)

    mock_client = MagicMock()
    mock_client.table.return_value = mock_table

    async def async_execute(query_builder):
        return mock_response

    monkeypatch.setattr(scheduler, "supabase", mock_client)
    monkeypatch.setattr(scheduler, "supabase_execute", async_execute)
    return mock_client, mock_response


async def test_should_scrape_no_history(mock_scheduler_deps):
    _, mock_resp = mock_scheduler_deps
    mock_resp.data = []
    result = await scheduler.should_scrape(1)
    assert result is True


async def test_should_scrape_within_interval(mock_scheduler_deps):
    _, mock_resp = mock_scheduler_deps
    now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        hours=12
    )
    mock_resp.data = [{"finished_at": now.isoformat()}]
    result = await scheduler.should_scrape(1)
    assert result is False


async def test_should_scrape_outside_interval(mock_scheduler_deps):
    _, mock_resp = mock_scheduler_deps
    now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        hours=25
    )
    mock_resp.data = [{"finished_at": now.isoformat()}]
    result = await scheduler.should_scrape(1)
    assert result is True
