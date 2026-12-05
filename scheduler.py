import asyncio
import datetime
from app.database import supabase, supabase_execute
from scrapers.mercadona import MercadonaScraper
from scrapers.consum import ConsumScraper
from app.logger import get_logger

logger = get_logger(__name__)


async def should_scrape(supermarket_id: int, interval_hours: int = 24) -> bool:
    query = (
        supabase.table("scrape_log")
        .select("finished_at")
        .eq("supermarket_id", supermarket_id)
        .eq("status", "success")
        .order("finished_at", desc=True)
        .limit(1)
    )
    try:
        res = await supabase_execute(query)
    except Exception as exc:
        logger.error(f"[Scheduler] Failed to query scrape_log: {exc}")
        return False

    if not res.data:
        logger.info(f"[Scheduler] No previous scrape found for supermarket {supermarket_id}")
        return True

    raw_ts = res.data[0]["finished_at"]
    if isinstance(raw_ts, str):
        raw_ts = raw_ts.replace("Z", "+00:00")
        last_finished = datetime.datetime.fromisoformat(raw_ts)
    else:
        last_finished = raw_ts

    should = (
        datetime.datetime.now(datetime.timezone.utc) - last_finished
    ) > datetime.timedelta(hours=interval_hours)

    if not should:
        logger.info(f"[Scheduler] Supermarket {supermarket_id} already scraped within {interval_hours}h, skipping.")
    return should


async def run_scraper(scraper, supermarket_id: int):
    logger.info(f"[Scheduler] Starting scraper for supermarket {supermarket_id}")
    try:
        log_entry = await supabase_execute(
            supabase.table("scrape_log").insert(
                {"supermarket_id": supermarket_id, "status": "running"}
            )
        )
        log_id = log_entry.data[0]["id"]
    except Exception as exc:
        logger.error(f"[Scheduler] Could not create scrape_log entry: {exc}")
        return

    try:
        count = await scraper.scrape()
        await supabase_execute(
            supabase.table("scrape_log")
            .update(
                {
                    "status": "success",
                    "finished_at": datetime.datetime.now(
                        datetime.timezone.utc
                    ).isoformat(),
                    "products_scraped": count,
                }
            )
            .eq("id", log_id)
        )
        logger.info(
            f"[Scheduler] Supermarket {supermarket_id} finished. Products: {count}"
        )
    except Exception as exc:
        logger.error(f"[Scheduler] Supermarket {supermarket_id} failed: {exc}")
        try:
            await supabase_execute(
                supabase.table("scrape_log")
                .update(
                    {
                        "status": "failed",
                        "finished_at": datetime.datetime.now(
                            datetime.timezone.utc
                        ).isoformat(),
                        "error_message": str(exc),
                    }
                )
                .eq("id", log_id)
            )
        except Exception as inner:
            logger.error(f"[Scheduler] Could not update failed status: {inner}")


async def main():
    logger.info("[Scheduler] Checking if scraping is due...")
    scrapers = [
        (MercadonaScraper(), 1),
        (ConsumScraper(), 2),
    ]
    for scraper, supermarket_id in scrapers:
        if await should_scrape(supermarket_id):
            await run_scraper(scraper, supermarket_id)
        else:
            logger.info(
                f"[Scheduler] Supermarket {supermarket_id} skipped."
            )
    logger.info("[Scheduler] Run complete.")


if __name__ == "__main__":
    asyncio.run(main())
