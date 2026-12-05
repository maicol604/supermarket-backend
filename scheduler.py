import asyncio
import datetime
from app import database
from app.catalog.maintenance import reclassify_existing_products
from app.config import settings
from scrapers.mercadona import MercadonaScraper
from scrapers.consum import ConsumScraper
from app.logger import get_logger

logger = get_logger(__name__)


async def should_scrape(
    supermarket_id: int, interval_hours: int | None = None
) -> bool:
    if interval_hours is None:
        interval_hours = settings.scrape_interval_hours

    try:
        row = await database.fetchrow(
            """
            SELECT finished_at
            FROM scrape_log
            WHERE supermarket_id = $1 AND status = 'success'
            ORDER BY finished_at DESC
            LIMIT 1
            """,
            supermarket_id,
        )
    except Exception as exc:
        logger.error(f"[Scheduler] Failed to query scrape_log: {exc}")
        return False

    if row is None:
        logger.info(f"[Scheduler] No previous scrape found for supermarket {supermarket_id}")
        return True

    raw_ts = row["finished_at"]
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
        log_id = await database.fetchval(
            """
            INSERT INTO scrape_log (supermarket_id, status)
            VALUES ($1, 'running')
            RETURNING id
            """,
            supermarket_id,
        )
    except Exception as exc:
        logger.error(f"[Scheduler] Could not create scrape_log entry: {exc}")
        return

    try:
        count = await scraper.scrape()
        await database.execute(
            """
            UPDATE scrape_log
            SET status = 'success',
                finished_at = $1,
                products_scraped = $2
            WHERE id = $3
            """,
            datetime.datetime.now(datetime.timezone.utc),
            count,
            log_id,
        )
        logger.info(
            f"[Scheduler] Supermarket {supermarket_id} finished. Products: {count}"
        )
    except Exception as exc:
        logger.error(f"[Scheduler] Supermarket {supermarket_id} failed: {exc}")
        try:
            await database.execute(
                """
                UPDATE scrape_log
                SET status = 'failed',
                    finished_at = $1,
                    error_message = $2
                WHERE id = $3
                """,
                datetime.datetime.now(datetime.timezone.utc),
                str(exc),
                log_id,
            )
        except Exception as inner:
            logger.error(f"[Scheduler] Could not update failed status: {inner}")


async def main():
    await database.connect_db()
    try:
        await reclassify_existing_products()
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
    finally:
        await database.close_db()


if __name__ == "__main__":
    asyncio.run(main())
