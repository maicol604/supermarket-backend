from fastapi import APIRouter, HTTPException
import app.database as db
from app.logger import get_logger

router = APIRouter(tags=["scraping"])
logger = get_logger(__name__)


@router.get("/scraping/last")
async def last_scrapes():
    try:
        res = await db.supabase_execute(
            db.supabase.table("scrape_log")
            .select("*, supermarkets(name)")
            .order("started_at", desc=True)
            .limit(10)
        )
        return res.data
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected error fetching scrape logs: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error fetching scrape logs.")


@router.get("/scraping/status")
async def scraping_status():
    """Devuelve un resumen rápido del estado actual del scraping."""
    try:
        total_products = await db.supabase_execute(
            db.supabase.table("products").select("*", count="exact")
        )
        last_scrapes = await db.supabase_execute(
            db.supabase.table("scrape_log")
            .select("*, supermarkets(name)")
            .order("started_at", desc=True)
            .limit(5)
        )
        return {
            "total_products": total_products.count if hasattr(total_products, "count") else 0,
            "last_scrapes": last_scrapes.data,
            "message": (
                "Products are being processed."
                if (total_products.count or 0) == 0
                else "Scraping is up to date."
            ),
        }
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected error in scraping status: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error.")
