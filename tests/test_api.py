def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_supermarkets(client, mock_supabase):
    mock_supabase.table.return_value.select.return_value.execute.return_value.data = [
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


def test_search_products(client, mock_supabase):
    mock_supabase.table.return_value.select.return_value.or_.return_value.eq.return_value.ilike.return_value.gte.return_value.lte.return_value.order.return_value.range.return_value.execute.return_value.data = [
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
            "supermarkets": {"name": "Mercadona"},
        }
    ]
    mock_supabase.table.return_value.select.return_value.or_.return_value.eq.return_value.ilike.return_value.gte.return_value.lte.return_value.order.return_value.range.return_value.execute.return_value.count = 1

    response = client.get("/api/products?q=leche")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    product = data["data"][0]
    assert product["name"] == "leche entera"
    assert product["supermarket_name"] == "Mercadona"


def test_scraping_last(client, mock_supabase):
    mock_supabase.table.return_value.select.return_value.order.return_value.limit.return_value.execute.return_value.data = [
        {
            "id": 1,
            "supermarket_id": 1,
            "started_at": "2024-01-01T00:00:00Z",
            "status": "success",
            "products_scraped": 500,
            "supermarkets": {"name": "Mercadona"},
        }
    ]
    response = client.get("/api/scraping/last")
    assert response.status_code == 200
    assert response.json()[0]["status"] == "success"
