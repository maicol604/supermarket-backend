def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_supermarkets(client, mock_database):
    mock_database.fetch.return_value = [
        {
            "id": 1,
            "name": "Mercadona",
            "base_url": "https://tienda.mercadona.es",
            "created_at": "2024-01-01T00:00:00Z",
        }
    ]
    response = client.get("/api/supermarkets")
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Mercadona"


def test_search_products(client, mock_database):
    mock_database.fetch.return_value = [
        {
            "id": 1,
            "supermarket_id": 1,
            "name": "leche entera",
            "raw_name": "Leche entera",
            "price": 1.20,
            "unit_amount": 1.0,
            "unit": "l",
            "price_per_unit": 1.20,
            "category": "Lácteos",
            "url": "http://example.com",
            "scraped_at": "2024-01-01T00:00:00Z",
            "supermarket_name": "Mercadona",
        }
    ]
    mock_database.fetchval.return_value = 1

    response = client.get("/api/products?q=leche")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    product = data["data"][0]
    assert product["name"] == "leche entera"
    assert product["supermarket_name"] == "Mercadona"


def test_search_without_supermarket_id_includes_all_stores(client, mock_database):
    mock_database.fetch.return_value = [
        {
            "id": 1,
            "supermarket_id": 1,
            "name": "Pollo entero fresco",
            "price": 4.5,
            "category": "Carnes",
            "canonical_category": "meat.poultry.fresh",
        },
        {
            "id": 2,
            "supermarket_id": 2,
            "name": "Pollo entero fresco",
            "price": 4.2,
            "category": "Aves",
            "canonical_category": "meat.poultry.fresh",
        },
    ]
    mock_database.fetchval.return_value = 2

    response = client.get("/api/products?q=pollo")

    assert response.status_code == 200
    assert {item["supermarket_id"] for item in response.json()["data"]} == {1, 2}
    assert {item["category"] for item in response.json()["data"]} == {"Aves frescas"}
    assert {item["source_category"] for item in response.json()["data"]} == {
        "Carnes",
        "Aves",
    }
    query, *params = mock_database.fetch.call_args.args
    assert "p.supermarket_id = $" not in query
    assert params[1] == ["meat.poultry.fresh", "meat.poultry.prepared"]
    assert params[2:4] == ["pollo%", "pollo"]


def test_scraping_last(client, mock_database):
    mock_database.fetch.return_value = [
        {
            "id": 1,
            "supermarket_id": 1,
            "started_at": "2024-01-01T00:00:00Z",
            "status": "success",
            "products_scraped": 500,
            "supermarket_name": "Mercadona",
        }
    ]
    response = client.get("/api/scraping/last")
    assert response.status_code == 200
    assert response.json()[0]["status"] == "success"


def test_list_promotions(client, mock_database):
    mock_database.fetchval.return_value = 1
    mock_database.fetch.return_value = [
        {
            "promotion_data": {"id": 9, "description": "Oferta semanal"},
            "product_data": {"id": 11},
            "supermarket_data": {"name": "Consum"},
        }
    ]

    response = client.get("/api/promotions?supermarket_id=2")

    assert response.status_code == 200
    assert response.json() == {
        "data": [
            {
                "id": 9,
                "description": "Oferta semanal",
                "products": {
                    "id": 11,
                    "source_category": None,
                    "category": None,
                },
                "supermarkets": {"name": "Consum"},
            }
        ],
        "total": 1,
    }
