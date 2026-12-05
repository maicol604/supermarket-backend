from typing import Optional
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query

import app.database as db
from app.catalog.classification import (
    category_label,
    resolve_category_filter,
    search_category_order,
)
from app.logger import get_logger
from app.models import PaginatedProducts, ProductOut

router = APIRouter(tags=["products"])
logger = get_logger(__name__)


def _row_to_product(row) -> ProductOut:
    product = dict(row)
    source_category = product.get("category")
    product["source_category"] = source_category
    product["category"] = category_label(product.get("canonical_category")) or source_category
    supermarkets = product.pop("supermarkets", None)
    if "supermarket_name" not in product and isinstance(supermarkets, dict):
        product["supermarket_name"] = supermarkets.get("name")
    elif "supermarket_name" not in product and isinstance(supermarkets, list) and supermarkets:
        product["supermarket_name"] = supermarkets[0].get("name")
    return ProductOut(**product)


def _append_filters(
    conditions: list[str],
    values: list[object],
    supermarket_id: int | None,
    category: str | None,
    min_price: float | None,
    max_price: float | None,
) -> None:
    if supermarket_id is not None:
        values.append(supermarket_id)
        conditions.append(f"p.supermarket_id = ${len(values)}")
    if category is not None:
        values.append(category)
        parameter = len(values)
        conditions.append(
            f"(p.canonical_category = ${parameter} "
            f"OR p.canonical_category LIKE ${parameter} || '.%')"
        )
    if min_price is not None:
        values.append(Decimal(str(min_price)))
        conditions.append(f"p.price >= ${len(values)}")
    if max_price is not None:
        values.append(Decimal(str(max_price)))
        conditions.append(f"p.price <= ${len(values)}")


def _query_order(categories_parameter: int) -> str:
    return f"""
        CASE
            WHEN p.canonical_category = ANY(${categories_parameter}::text[])
                THEN array_position(
                    ${categories_parameter}::text[], p.canonical_category
                )
            WHEN p.canonical_category LIKE 'pet.food.%' THEN 100
            ELSE 50
        END,
        CASE
            WHEN unaccent(lower(p.name)) LIKE unaccent(lower(${categories_parameter + 1}))
                THEN 0
            ELSE 1
        END,
        similarity(unaccent(lower(p.name)), unaccent(lower(${categories_parameter + 2}))) DESC,
        p.price_per_unit ASC NULLS LAST,
        p.name ASC
    """


@router.get("/products", response_model=PaginatedProducts)
async def search_products(
    q: Optional[str] = Query(None, description="Texto a buscar"),
    supermarket_id: Optional[int] = None,
    category: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=500),
):
    category_code = resolve_category_filter(category) if category else None
    if category and category_code is None:
        raise HTTPException(
            status_code=422,
            detail="Categoría desconocida. Usa un código canónico o un alias admitido.",
        )

    try:
        offset = (page - 1) * limit
        conditions = ["TRUE"]
        values: list[object] = []
        if q:
            values.append(f"%{q}%")
            pattern_parameter = len(values)
            conditions.append(
                f"""
                (
                    unaccent(lower(p.name)) LIKE unaccent(lower(${pattern_parameter}))
                    OR unaccent(lower(coalesce(p.raw_name, '')))
                       LIKE unaccent(lower(${pattern_parameter}))
                    OR unaccent(lower(coalesce(p.brand, '')))
                       LIKE unaccent(lower(${pattern_parameter}))
                )
                """
            )
        _append_filters(
            conditions,
            values,
            supermarket_id,
            category_code,
            min_price,
            max_price,
        )
        where_clause = " AND ".join(conditions)
        total = await db.fetchval(
            f"SELECT COUNT(*) FROM products p WHERE {where_clause}",
            *values,
        )

        order_clause = "p.id ASC"
        if q:
            priority_categories = search_category_order(q)
            values.extend((priority_categories, f"{q}%", q))
            categories_parameter = len(values) - 2
            order_clause = _query_order(categories_parameter)
        limit_parameter = len(values) + 1
        offset_parameter = len(values) + 2
        products = await db.fetch(
            f"""
            SELECT p.*, s.name AS supermarket_name
            FROM products p
            LEFT JOIN supermarkets s ON s.id = p.supermarket_id
            WHERE {where_clause}
            ORDER BY {order_clause}
            LIMIT ${limit_parameter} OFFSET ${offset_parameter}
            """,
            *values,
            limit,
            offset,
        )

        if total == 0:
            logger.info("No products found in database yet — scraping may still be in progress.")
        return PaginatedProducts(
            data=[_row_to_product(product) for product in products],
            total=total or 0,
        )
    except ConnectionError as exc:
        logger.error(str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Unexpected error fetching products: %s", exc)
        raise HTTPException(status_code=500, detail="Internal server error fetching products.")


@router.get("/compare")
async def compare_product(
    name: str,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
):
    try:
        values: list[object] = [f"%{name}%"]
        conditions = [
            "(unaccent(lower(p.name)) LIKE unaccent(lower($1)) "
            "OR unaccent(lower(coalesce(p.raw_name, ''))) LIKE unaccent(lower($1)))"
        ]
        if amount is not None and unit:
            values.extend((Decimal(str(amount)), unit.lower()))
            conditions.extend(
                (
                    f"p.unit_amount = ${len(values) - 1}",
                    f"p.unit = ${len(values)}",
                )
            )
        categories = search_category_order(name)
        values.extend((categories, f"{name}%", name))
        categories_parameter = len(values) - 2
        rows = await db.fetch(
            f"""
            SELECT p.*, s.name AS supermarket_name
            FROM products p
            LEFT JOIN supermarkets s ON s.id = p.supermarket_id
            WHERE {" AND ".join(conditions)}
            ORDER BY {_query_order(categories_parameter)}
            """,
            *values,
        )
        return [_row_to_product(row) for row in rows]
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Unexpected error in compare: %s", exc)
        raise HTTPException(status_code=500, detail="Internal server error comparing products.")
