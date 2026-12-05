from fastapi import APIRouter, HTTPException

import app.database as db
from app.logger import get_logger

router = APIRouter(tags=["scraping"])
logger = get_logger(__name__)


def _with_supermarket_name(row):
    result = dict(row)
    name = result.pop("supermarket_name", None)
    result["supermarkets"] = {"name": name} if name is not None else None
    return result


@router.get("/scraping/last")
async def last_scrapes():
    try:
        rows = await db.fetch(
            """
            SELECT sl.*, s.name AS supermarket_name
            FROM scrape_log sl
            LEFT JOIN supermarkets s ON s.id = sl.supermarket_id
            ORDER BY sl.started_at DESC
            LIMIT 10
            """
        )
        return [_with_supermarket_name(row) for row in rows]
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Unexpected error fetching scrape logs: %s", exc)
        raise HTTPException(status_code=500, detail="Internal server error fetching scrape logs.")


@router.get("/scraping/status")
async def scraping_status():
    """Devuelve un resumen rápido del estado actual del scraping."""
    try:
        total_products = await db.fetchval("SELECT COUNT(*) FROM products")
        rows = await db.fetch(
            """
            SELECT sl.*, s.name AS supermarket_name
            FROM scrape_log sl
            LEFT JOIN supermarkets s ON s.id = sl.supermarket_id
            ORDER BY sl.started_at DESC
            LIMIT 5
            """
        )
        return {
            "total_products": total_products or 0,
            "last_scrapes": [_with_supermarket_name(row) for row in rows],
            "message": (
                "Products are being processed."
                if not total_products
                else "Scraping is up to date."
            ),
        }
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error("Unexpected error in scraping status: %s", exc)
        raise HTTPException(status_code=500, detail="Internal server error.")
