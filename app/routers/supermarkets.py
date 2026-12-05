from fastapi import APIRouter, HTTPException
import app.database as db
from app.logger import get_logger

router = APIRouter(tags=["supermarkets"])
logger = get_logger(__name__)


@router.get("/supermarkets")
async def list_supermarkets():
    try:
        res = await db.supabase_execute(db.supabase.table("supermarkets").select("*"))
        return res.data
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected error fetching supermarkets: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error fetching supermarkets.")
