from fastapi import APIRouter, Query, HTTPException
from typing import Optional
import app.database as db
from app.models import ProductOut, PaginatedProducts
from app.logger import get_logger

router = APIRouter(tags=["products"])
logger = get_logger(__name__)


def _row_to_product(row: dict) -> ProductOut:
    """Convierte una fila cruda de Supabase (con join o RPC) en ProductOut."""
    # Si viene de una query REST con JOIN, supermarkets está presente
    if "supermarkets" in row and "supermarket_name" not in row:
        supermarkets = row.pop("supermarkets", None)
        if isinstance(supermarkets, dict):
            row["supermarket_name"] = supermarkets.get("name")
        elif isinstance(supermarkets, list) and supermarkets:
            row["supermarket_name"] = supermarkets[0].get("name")
    # Si por alguna razón no hay supermarket_name ni supermarkets, dejarlo como None (default del modelo)
    return ProductOut(**row)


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
    try:
        offset = (page - 1) * limit

        if q:
            # Usar función RPC para búsqueda con ordenamiento por prefijo + alfabético
            rpc_query = db.supabase.rpc(
                "search_products",
                {
                    "search_term": q,
                    "supermarket_id_filter": supermarket_id,
                    "category_filter": category,
                    "min_price_filter": min_price,
                    "max_price_filter": max_price,
                    "page_limit": limit,
                    "page_offset": offset,
                },
            )
            res = await db.supabase_execute(rpc_query)
            products = [_row_to_product(p) for p in res.data]

            # Count vía función RPC con unaccent
            count_query = db.supabase.rpc(
                "count_search_products",
                {
                    "search_term": q,
                    "supermarket_id_filter": supermarket_id,
                    "category_filter": category,
                    "min_price_filter": min_price,
                    "max_price_filter": max_price,
                },
            )
            count_res = await db.supabase_execute(count_query)
            # La función RPC puede devolver un int, [int], [{"total": N}], etc.
            count_data = count_res.data
            if isinstance(count_data, int):
                total = count_data
            elif isinstance(count_data, list) and count_data:
                first = count_data[0]
                if isinstance(first, int):
                    total = first
                elif isinstance(first, dict):
                    total = (
                        first.get("total")
                        or first.get("count")
                        or first.get("count_search_products")
                        or len(products)
                    )
                else:
                    total = len(products)
            else:
                total = len(products)
        else:
            # Sin query: comportamiento normal con paginación SQL
            query = db.supabase.table("products").select("*, supermarkets(name)", count="exact")

            if supermarket_id is not None:
                query = query.eq("supermarket_id", supermarket_id)
            if category:
                query = query.ilike("category", f"%{category}%")
            if min_price is not None:
                query = query.gte("price", min_price)
            if max_price is not None:
                query = query.lte("price", max_price)

            query = query.order("id", desc=False)

            res = await db.supabase_execute(query.range(offset, offset + limit - 1))
            products = [_row_to_product(p) for p in res.data]
            total = res.count if hasattr(res, "count") and res.count is not None else len(products)

        if total == 0:
            logger.info("No products found in database yet — scraping may still be in progress.")

        return PaginatedProducts(data=products, total=total)
    except ConnectionError as exc:
        logger.error(str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected error fetching products: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error fetching products.")


@router.get("/compare")
async def compare_product(
    name: str,
    amount: Optional[float] = None,
    unit: Optional[str] = None,
):
    try:
        query = (
            db.supabase.table("products")
            .select("*, supermarkets(name)")
            .ilike("name", f"%{name.lower()}%")
        )
        if amount is not None and unit:
            query = query.eq("unit_amount", amount).eq("unit", unit.lower())

        res = await db.supabase_execute(query.order("price_per_unit", desc=False))
        return [_row_to_product(p) for p in res.data]
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected error in compare: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error comparing products.")
