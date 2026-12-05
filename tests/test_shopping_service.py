import pytest
from app.services.shopping_service import (
    group_by_supermarket,
    format_shopping_list,
    format_product_options,
    format_product_confirmation,
)


def test_group_by_supermarket():
    items = [
        {"name": "a", "supermarket_name": "Mercadona"},
        {"name": "b", "supermarket_name": "Consum"},
        {"name": "c", "supermarket_name": "Mercadona"},
    ]
    groups = group_by_supermarket(items)
    assert len(groups["Mercadona"]) == 2
    assert len(groups["Consum"]) == 1


def test_format_shopping_list_empty():
    text = format_shopping_list([])
    assert "vacía" in text


def test_format_shopping_list_with_items():
    items = [
        {
            "raw_name": "Leche",
            "supermarket_name": "Mercadona",
            "price": 1.19,
            "unit_amount": 1.0,
            "unit": "l",
            "price_per_unit": 1.19,
        },
        {
            "raw_name": "Aceite",
            "supermarket_name": "Consum",
            "price": 3.50,
            "unit_amount": 1.0,
            "unit": "l",
            "price_per_unit": 3.50,
        },
    ]
    text = format_shopping_list(items)
    assert "Mercadona" in text
    assert "Consum" in text
    assert "4.69€" in text


def test_format_product_options():
    options = [
        {"name": "Pollo Entero", "raw_name": "Pollo Entero", "price": 5.0, "supermarket_name": "Mercadona", "unit": "kg", "price_per_unit": 3.5},
        {"name": "Pollo Limpio", "raw_name": "Pollo Limpio", "price": 4.5, "supermarket_name": "Consum", "unit": "kg", "price_per_unit": 3.2},
    ]
    text = format_product_options("pollo", options)
    assert "pollo" in text
    assert "Pollo Entero" in text
    assert "Mercadona" in text
    assert "1." in text
    assert "2." in text


def test_format_product_confirmation():
    product = {
        "name": "Leche",
        "raw_name": "Leche Entera",
        "price": 1.19,
        "supermarket_name": "Mercadona",
    }
    text = format_product_confirmation(product)
    assert "Leche Entera" in text
    assert "1.19€" in text
    assert "Mercadona" in text
