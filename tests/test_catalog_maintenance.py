from app.catalog import maintenance


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeConnection:
    def __init__(self):
        self.executemany_calls = []

    def transaction(self):
        return FakeTransaction()

    async def execute(self, query, *args):
        return "OK"

    async def executemany(self, query, values):
        self.executemany_calls.append((query, values))

    async def fetch(self, query, *args):
        return [
            {
                "id": 1,
                "name": "pollo entero fresco",
                "raw_name": "Pollo entero fresco",
                "category": "Carnes",
                "source_payload": "{}",
            },
            {
                "id": 2,
                "name": "pollo entero fresco",
                "raw_name": "Pollo entero fresco",
                "category": "Aves",
                "source_payload": "{}",
            },
        ]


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


async def test_reclassifies_existing_products_independent_of_source_category(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(
        maintenance.db,
        "get_pool",
        lambda: FakePool(connection),
    )

    updated = await maintenance.reclassify_existing_products()

    product_updates = connection.executemany_calls[-1][1]
    assert updated == 2
    assert product_updates[0][0] == product_updates[1][0] == "meat.poultry.fresh"
