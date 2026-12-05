import datetime
from unittest.mock import AsyncMock

import pytest

import scheduler


@pytest.fixture
def mock_scheduler_deps(monkeypatch):
    fetchrow = AsyncMock(return_value=None)
    monkeypatch.setattr(scheduler.database, "fetchrow", fetchrow)
    return fetchrow


async def test_should_scrape_no_history(mock_scheduler_deps):
    fetchrow = mock_scheduler_deps
    fetchrow.return_value = None
    result = await scheduler.should_scrape(1)
    assert result is True


async def test_should_scrape_within_interval(mock_scheduler_deps):
    fetchrow = mock_scheduler_deps
    now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        hours=12
    )
    fetchrow.return_value = {"finished_at": now}
    result = await scheduler.should_scrape(1)
    assert result is False


async def test_should_scrape_outside_interval(mock_scheduler_deps):
    fetchrow = mock_scheduler_deps
    now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=8)
    fetchrow.return_value = {"finished_at": now}
    result = await scheduler.should_scrape(1, interval_hours=168)
    assert result is True
