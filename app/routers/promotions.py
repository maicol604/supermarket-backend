import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

import app.database as db
from app.catalog.classification import category_label
from app.logger import get_logger

router = APIRouter(tags=["promotions"])
logger = get_logger(__name__)


def _decode_json(value):
    return json.loads(value) if isinstance(value, str) else value


@router.get("/promotions")
async def list_promotions(
    supermarket_id: Optional[int] = None,
    active_only: bool = True,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
):
    """Lista promociones persistidas, conservando el producto y su tienda."""
    try:
        offset = (page - 1) * limit
        values = []
        conditions = ["TRUE"]
        if supermarket_id is not None:
            values.append(supermarket_id)
            conditions.append(f"pr.supermarket_id = ${len(values)}")
        if active_only:
            values.append(datetime.now(timezone.utc))
            now_parameter = len(values)
            conditions.extend(
                (
                    "pr.is_active = TRUE",
                    f"(pr.starts_at IS NULL OR pr.starts_at <= ${now_parameter})",
                    f"(pr.ends_at IS NULL OR pr.ends_at >= ${now_parameter})",
                )
            )
        where_clause = " AND ".join(conditions)

        total = await db.fetchval(
            f"SELECT COUNT(*) FROM promotions pr WHERE {where_clause}",
            *values,
        )
        rows = await db.fetch(
            f"""
            SELECT
                to_jsonb(pr) AS promotion_data,
                to_jsonb(p) AS product_data,
                jsonb_build_object('name', s.name) AS supermarket_data
            FROM promotions pr
            JOIN products p ON p.id = pr.product_id
            JOIN supermarkets s ON s.id = pr.supermarket_id
            WHERE {where_clause}
            ORDER BY pr.starts_at DESC NULLS LAST
            LIMIT ${len(values) + 1} OFFSET ${len(values) + 2}
            """,
            *values,
            limit,
            offset,
        )
        data = []
        for row in rows:
            promotion = _decode_json(row["promotion_data"])
            product = _decode_json(row["product_data"])
            product["source_category"] = product.get("category")
            product["category"] = (
                category_label(product.get("canonical_category"))
                or product.get("category")
            )
            promotion["products"] = product
            promotion["supermarkets"] = _decode_json(row["supermarket_data"])
            data.append(promotion)
        return {"data": data, "total": total or 0}
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Unexpected error fetching promotions: %s", exc)
        raise HTTPException(status_code=500, detail="Internal server error fetching promotions.")
