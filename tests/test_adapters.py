import pytest
from scrapers.adapters.mercadona_adapter import adapt_mercadona_product
from scrapers.adapters.consum_adapter import adapt_consum_product


# ============== MERCADONA ==============

def test_adapt_mercadona_product_complete():
    raw = {
        "id": "4241",
        "display_name": "Aceite de oliva 0,4º Hacendado",
        "share_url": "https://tienda.mercadona.es/product/4241/aceite-oliva-04o-hacendado-garrafa",
        "thumbnail": "https://prod-mercadona.imgix.net/images/aceite.jpg",
        "price_instructions": {
            "unit_price": "18.75",
            "unit_size": 5.0,
            "size_format": "l",
            "reference_price": "3.750",
        },
    }
    result = adapt_mercadona_product(raw, category_name="Aceite de oliva")

    assert result["supermarket_id"] == 1
    assert result["raw_name"] == "Aceite de oliva 0,4º Hacendado"
    assert result["price"] == 18.75
    assert result["unit_amount"] == 5.0
    assert result["unit"] == "l"
    assert result["price_per_unit"] == 3.75
    assert result["category"] == "Aceite de oliva"
    assert result["canonical_name"] == result["name"]
    assert result["source_product_id"] == "4241"
    assert result["url"] == "https://tienda.mercadona.es/product/4241/aceite-oliva-04o-hacendado-garrafa"
    assert result["image_url"] == "https://prod-mercadona.imgix.net/images/aceite.jpg"


def test_adapt_mercadona_product_with_packaging():
    raw = {
        "id": "4241",
        "display_name": "Aceite de oliva 0,4º Hacendado",
        "packaging": "Garrafa",
        "share_url": "https://tienda.mercadona.es/product/4241",
        "price_instructions": {
            "unit_price": "18.75",
            "unit_size": 5.0,
            "size_format": "l",
            "reference_price": "3.750",
        },
    }
    result = adapt_mercadona_product(raw, category_name="Aceite de oliva")
    assert result["raw_name"] == "Aceite de oliva 0,4º Hacendado (Garrafa)"
    assert "garrafa" in result["name"]


def test_adapt_mercadona_product_packaging_already_in_name():
    raw = {
        "id": "4241",
        "display_name": "Aceite de oliva 0,4º Hacendado Garrafa",
        "packaging": "Garrafa",
        "price_instructions": {
            "unit_price": "18.75",
            "unit_size": 5.0,
            "size_format": "l",
            "reference_price": "3.750",
        },
    }
    result = adapt_mercadona_product(raw)
    assert result["raw_name"] == "Aceite de oliva 0,4º Hacendado Garrafa"


def test_adapt_mercadona_product_minimal():
    raw = {
        "id": "9999",
        "display_name": "Leche entera Hacendado",
        "share_url": None,
        "slug": "leche-entera",
        "price_instructions": {
            "unit_price": "5.76",
            "unit_size": None,
            "size_format": None,
            "reference_price": None,
        },
    }
    result = adapt_mercadona_product(raw)

    assert result["price"] == 5.76
    assert result["unit_amount"] is None
    assert result["unit"] is None
    assert result["price_per_unit"] is None
    assert result["url"] == "https://tienda.mercadona.es/product/9999/leche-entera"


def test_adapt_mercadona_product_missing_price_instructions():
    raw = {
        "id": "1111",
        "display_name": "Producto sin precio",
    }
    result = adapt_mercadona_product(raw)
    assert result is None


def test_adapt_mercadona_product_display_name_none():
    raw = {
        "id": "2222",
        "display_name": None,
        "price_instructions": {
            "unit_price": "1.50",
            "unit_size": 1.0,
            "size_format": "l",
        },
    }
    result = adapt_mercadona_product(raw)
    assert result is None


def test_adapt_mercadona_product_price_none():
    raw = {
        "id": "3333",
        "display_name": "Producto gratis",
        "price_instructions": {
            "unit_price": None,
            "unit_size": 1.0,
            "size_format": "l",
        },
    }
    result = adapt_mercadona_product(raw)
    assert result is None


# ============== CONSUM ==============

def test_adapt_consum_product_complete():
    raw = {
        "id": 5937,
        "productData": {
            "name": "Sal Fina Bolsa",
            "description": "Sal Fina Bolsa 1000 Gr",
            "url": "https://tienda.consum.es/es/p/sal-fina-bolsa/7080745",
            "format": "Bolsa",
        },
        "media": [
            {"url": "https://cdn-consum.aktiosdigitalservices.com/tol/consum/media/product/img/300x300/7080745.jpg", "order": 1, "type": "P"}
        ],
        "priceData": {
            "prices": [
                {
                    "value": {
                        "centAmount": 0.40,
                        "centUnitAmount": 0.40,
                    }
                }
            ],
            "unitPriceUnitType": "1 Kg",
        },
        "categories": [{"id": 1614, "name": "Sal"}],
    }
    result = adapt_consum_product(raw)

    assert result["supermarket_id"] == 2
    assert result["raw_name"] == "Sal Fina Bolsa"
    assert result["name"] == "sal fina bolsa"
    assert result["price"] == 0.40
    assert result["unit_amount"] == 1000.0
    assert result["unit"] == "g"
    assert result["price_per_unit"] == 0.40
    assert result["category"] == "Sal"
    assert result["canonical_amount"] == 1000.0
    assert result["canonical_unit"] == "g"
    assert result["url"] == "https://tienda.consum.es/es/p/sal-fina-bolsa/7080745"
    assert result["image_url"] == "https://cdn-consum.aktiosdigitalservices.com/tol/consum/media/product/img/300x300/7080745.jpg"


def test_adapt_consum_product_pack():
    raw = {
        "productData": {
            "name": "Yogur Natural Pack",
            "description": "Yogur Natural Pack de 8 Unidades 8 x 120 Gr",
            "url": "https://tienda.consum.es/es/p/yogur/123",
        },
        "priceData": {
            "prices": [{"value": {"centAmount": 1.99, "centUnitAmount": 6.76}}],
        },
        "categories": [{"name": "Yogur natural"}],
    }
    result = adapt_consum_product(raw)

    assert result["unit_amount"] == 960.0  # 8 x 120
    assert result["unit"] == "g"
    assert result["price"] == 1.99
    assert result["price_per_unit"] == 6.76


def test_adapt_consum_product_liquid():
    raw = {
        "productData": {
            "name": "Agua Mineral Natural",
            "description": "Agua Mineral Natural. Botella 1,5 L",
            "url": "https://tienda.consum.es/es/p/agua/456",
        },
        "priceData": {
            "prices": [{"value": {"centAmount": 0.73, "centUnitAmount": 0.49}}],
        },
        "categories": [{"name": "Agua sin gas"}],
    }
    result = adapt_consum_product(raw)

    assert result["unit_amount"] == 1.5
    assert result["unit"] == "l"
    assert result["price"] == 0.73


def test_adapt_consum_product_invalid():
    # Sin nombre
    assert adapt_consum_product({"productData": {"name": None}}) is None
    # Sin precio
    assert adapt_consum_product({
        "productData": {"name": "Test", "description": "Test"},
        "priceData": {"prices": []},
    }) is None
    # Precio None
    assert adapt_consum_product({
        "productData": {"name": "Test", "description": "Test"},
        "priceData": {"prices": [{"value": {"centAmount": None}}]},
    }) is None


def test_adapt_consum_product_no_unit_in_description():
    raw = {
        "productData": {
            "name": "Producto sin medida",
            "description": "Producto sin medida en descripción",
            "url": "https://tienda.consum.es/es/p/test/789",
        },
        "priceData": {
            "prices": [{"value": {"centAmount": 5.00, "centUnitAmount": 5.00}}],
        },
        "categories": [],
    }
    result = adapt_consum_product(raw)

    assert result["unit_amount"] is None
    assert result["unit"] is None
    assert result["price"] == 5.00


def test_adapt_consum_product_captures_promotion_dates_and_source_data():
    offer = {
        "promotionId": 801,
        "promotionType": 0,
        "shortDescription": "Oferta",
        "from": "2026-12-01T00:00:00Z",
        "to": "2026-12-08T00:00:00Z",
    }
    raw = {
        "id": 77,
        "productData": {"name": "Leche entera", "description": "Leche 1 L"},
        "priceData": {"prices": [{"value": {"centAmount": 1.2}}]},
        "offers": [offer],
    }

    result = adapt_consum_product(raw)

    assert result["_promotions"][0]["source_promotion_id"] == "801"
    assert result["_promotions"][0]["starts_at"] == "2026-12-01T00:00:00Z"
    assert result["_promotions"][0]["source_payload"] == offer


def test_retailer_category_differences_map_same_poultry_product_to_one_category():
    mercadona = adapt_mercadona_product(
        {
            "id": "m-1",
            "display_name": "Pollo entero fresco",
            "price_instructions": {"unit_price": "4.50"},
        },
        category_name="Carnes",
    )
    consum = adapt_consum_product(
        {
            "id": "c-1",
            "productData": {
                "name": "Pollo entero fresco",
                "description": "Pollo entero fresco",
            },
            "priceData": {"prices": [{"value": {"centAmount": 4.20}}]},
            "categories": [{"name": "Aves"}],
        }
    )

    assert mercadona["canonical_category"] == consum["canonical_category"]
    assert mercadona["canonical_category"] == "meat.poultry.fresh"


def test_adapt_consum_product_captures_promotion_dates_and_source_data():
    offer = {
        "promotionId": 801,
        "promotionType": 0,
        "shortDescription": "Oferta",
        "from": "2026-12-01T00:00:00Z",
        "to": "2026-12-08T00:00:00Z",
    }
    raw = {
        "id": 77,
        "productData": {"name": "Leche entera", "description": "Leche 1 L"},
        "priceData": {"prices": [{"value": {"centAmount": 1.2}}]},
        "offers": [offer],
    }

    result = adapt_consum_product(raw)

    assert result["_promotions"][0]["source_promotion_id"] == "801"
    assert result["_promotions"][0]["starts_at"] == "2026-12-01T00:00:00Z"
    assert result["_promotions"][0]["source_payload"] == offer
