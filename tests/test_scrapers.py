import pytest
import respx
from httpx import Response
from scrapers.mercadona import MercadonaScraper
from scrapers.consum import ConsumScraper
from scrapers.base import BaseScraper


@pytest.fixture
def mercadona_scraper():
    return MercadonaScraper()


@pytest.fixture
def consum_scraper():
    return ConsumScraper()


@respx.mock
async def test_mercadona_scrape_success(monkeypatch, mercadona_scraper):
    async def persist_noop(self, *args, **kwargs):
        return None

    monkeypatch.setattr(BaseScraper, "persist_catalog_batch", persist_noop)

    # Mock categorías padre
    route_cats = respx.get("https://tienda.mercadona.es/api/categories/?lang=es").mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {
                        "id": 12,
                        "name": "Aceite, especias y salsas",
                        "categories": [
                            {"id": 112, "name": "Aceite, vinagre y sal"}
                        ],
                    }
                ]
            },
        )
    )

    # Mock subcategoría 112 → devuelve hojas con productos
    route_sub = respx.get("https://tienda.mercadona.es/api/categories/112/?lang=es").mock(
        return_value=Response(
            200,
            json={
                "categories": [
                    {
                        "id": 420,
                        "name": "Aceite de oliva",
                        "products": [
                            {
                                "id": "4241",
                                "display_name": "Aceite de oliva 0,4º Hacendado",
                                "share_url": "https://tienda.mercadona.es/product/4241",
                                "price_instructions": {
                                    "unit_price": "18.75",
                                    "unit_size": 5.0,
                                    "size_format": "l",
                                    "reference_price": "3.750",
                                },
                            }
                        ],
                    }
                ]
            },
        )
    )

    count = await mercadona_scraper.scrape()
    assert count == 1
    assert route_cats.called
    assert route_sub.called


async def test_mercadona_normalize_and_parse(mercadona_scraper):
    assert mercadona_scraper.normalize_name("  Hacendado LECHE  ") == "leche"
    amount, unit = mercadona_scraper.parse_unit("1.5 kg")
    assert amount == 1.5
    assert unit == "kg"
    amount2, unit2 = mercadona_scraper.parse_unit("6 x 33 cl")
    assert amount2 == 198.0
    assert unit2 == "cl"


@respx.mock
async def test_consum_scrape_success(monkeypatch, consum_scraper):
    async def persist_noop(self, *args, **kwargs):
        return None

    monkeypatch.setattr(BaseScraper, "persist_catalog_batch", persist_noop)

    base_url = "https://tienda.consum.es/api/rest/V1.0/catalog/product"

    # Primera página: 2 productos, totalCount=150 (forzar 2 páginas)
    route_page1 = respx.get(base_url).mock(
        side_effect=[
            Response(200, json={
                "totalCount": 150,
                "hasMore": True,
                "products": [
                    {
                        "id": 1,
                        "productData": {
                            "name": "Leche Entera",
                            "description": "Leche Entera 1 L",
                            "url": "https://tienda.consum.es/es/p/leche/1",
                        },
                        "priceData": {
                            "prices": [{"value": {"centAmount": 1.19, "centUnitAmount": 1.19}}]
                        },
                        "categories": [{"name": "Leche"}],
                    },
                    {
                        "id": 2,
                        "productData": {
                            "name": "Agua Mineral",
                            "description": "Agua Mineral 1,5 L",
                            "url": "https://tienda.consum.es/es/p/agua/2",
                        },
                        "priceData": {
                            "prices": [{"value": {"centAmount": 0.73, "centUnitAmount": 0.49}}]
                        },
                        "categories": [{"name": "Agua"}],
                    },
                ]
            }),
            # Segunda página: 1 producto
            Response(200, json={
                "totalCount": 150,
                "hasMore": False,
                "products": [
                    {
                        "id": 3,
                        "productData": {
                            "name": "Yogur Natural",
                            "description": "Yogur Natural Pack 8 x 120 Gr",
                            "url": "https://tienda.consum.es/es/p/yogur/3",
                        },
                        "priceData": {
                            "prices": [{"value": {"centAmount": 1.99, "centUnitAmount": 6.76}}]
                        },
                        "categories": [{"name": "Yogur"}],
                    },
                ]
            }),
        ]
    )

    count = await consum_scraper.scrape()
    assert count == 3
    assert route_page1.call_count == 2
