import json

from scrapers.base import BaseScraper


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeConnection:
    def __init__(self):
        self.executemany_calls = []
        self.execute_calls = []
        self.fetch_calls = []

    def transaction(self):
        return FakeTransaction()

    async def executemany(self, query, values):
        self.executemany_calls.append((query, values))

    async def fetch(self, query, *args):
        self.fetch_calls.append((query, args))
        return [{"id": 41, "source_product_id": "mercadona:123"}]

    async def execute(self, query, *args):
        self.execute_calls.append((query, args))


class FakeAcquire:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakePool:
    def __init__(self, connection):
        self.connection = connection

    def acquire(self):
        return FakeAcquire(self.connection)


class FakeScraper(BaseScraper):
    async def scrape(self):
        return 0


async def test_persist_catalog_batch_writes_products_prices_and_promotions(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(
        "scrapers.base.db.get_pool",
        lambda: FakePool(connection),
    )
    scraper = FakeScraper()
    row = {
        "supermarket_id": 1,
        "name": "pollo fresco",
        "raw_name": "Pollo fresco",
        "canonical_name": "pollo fresco",
        "data_provider": "mercadona_web_api",
        "source_product_id": "mercadona:123",
        "source_payload": {"id": 123},
        "price": 4.5,
        "classification_method": "rules",
        "classification_confidence": 0.9,
        "is_active": True,
        "last_seen_at": "2026-12-05T10:00:00+00:00",
        "_promotions": [
            {
                "source_promotion_id": "offer-1",
                "promotion_type": "discount",
                "description": "Oferta",
                "source_payload": {"id": "offer-1"},
            }
        ],
    }

    await scraper.persist_catalog_batch(1, [row])

    assert len(connection.executemany_calls) == 3
    product_query, product_values = connection.executemany_calls[0]
    assert "ON CONFLICT (supermarket_id, source_product_id)" in product_query
    assert json.loads(product_values[0][-3]) == {"id": 123}
    assert len(connection.execute_calls) == 1
    assert "UPDATE promotions" in connection.execute_calls[0][0]
    assert connection.executemany_calls[1][0].lstrip().startswith(
        "INSERT INTO price_observations"
    )
    assert connection.executemany_calls[2][0].lstrip().startswith(
        "INSERT INTO promotions"
    )
