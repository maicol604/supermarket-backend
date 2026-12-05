import math
import asyncio
import httpx
from typing import Any
from .base import BaseScraper
from .adapters import adapt_consum_product
import app.database as db
from app.logger import get_logger

logger = get_logger(__name__)


class ConsumScraper(BaseScraper):
    BASE_API = "https://tienda.consum.es/api/rest/V1.0/catalog/product"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }
    LIMIT = 100

    async def scrape(self) -> int:
        logger.info("[Consum] Starting scrape...")
        async with httpx.AsyncClient(
            headers=self.HEADERS, follow_redirects=True, timeout=30.0
        ) as client:
            # 1. Primera request para obtener totalCount
            first_batch = await self._fetch_page(client, offset=0)
            if first_batch is None:
                logger.error("[Consum] Failed to fetch first page")
                return 0

            total_count = first_batch.get("totalCount", 0)
            if total_count == 0:
                logger.warning("[Consum] No products found")
                return 0

            logger.info(f"[Consum] Total products to scrape: {total_count}")

            # Procesar primera página
            total_processed = await self._process_batch(first_batch.get("products", []))

            # 2. Calcular páginas restantes
            total_pages = math.ceil(total_count / self.LIMIT)
            logger.info(f"[Consum] Total pages: {total_pages}")

            for page in range(1, total_pages):
                offset = page * self.LIMIT
                batch = await self._fetch_page(client, offset=offset)
                if batch is None:
                    logger.error(f"[Consum] Failed to fetch page at offset {offset}")
                    continue

                count = await self._process_batch(batch.get("products", []))
                total_processed += count

                # Delay ético
                await asyncio.sleep(0.3)

            logger.info(f"[Consum] Finished. Total products processed: {total_processed}")
            return total_processed

    async def _fetch_page(self, client: httpx.AsyncClient, offset: int) -> dict[str, Any] | None:
        params = {
            "page": 1,
            "limit": self.LIMIT,
            "offset": offset,
            "orderById": 5,
            "showProducts": "true",
            "showRecommendations": "false",
            "includeFilters": "false",
        }
        try:
            resp = await client.get(self.BASE_API, params=params)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.error(f"[Consum] Error fetching page offset={offset}: {exc}")
            return None

    async def _process_batch(self, products: list[dict[str, Any]]) -> int:
        if not products:
            return 0

        rows = []
        skipped = 0
        for p in products:
            adapted = adapt_consum_product(p)
            if adapted is not None:
                rows.append(adapted)
            else:
                skipped += 1

        if skipped:
            logger.warning(
                f"[Consum] Skipped {skipped}/{len(products)} invalid products in batch"
            )

        if rows:
            deduped = self._deduplicate_batch(rows)
            await self._upsert_batch(deduped)
            return len(deduped)
        return 0

    @staticmethod
    def _deduplicate_batch(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Evita el error ON CONFLICT de PostgreSQL cuando dos productos
        dentro del mismo batch comparten (supermarket_id, name, unit_amount, unit).
        """
        seen = {}
        duplicates = 0
        for row in rows:
            key = (
                row.get("supermarket_id"),
                row.get("name"),
                row.get("unit_amount"),
                row.get("unit"),
            )
            if key in seen:
                duplicates += 1
                existing = seen[key]
                if (row.get("price") or 0) < (existing.get("price") or float("inf")):
                    seen[key] = row
            else:
                seen[key] = row

        if duplicates:
            logger.warning(
                f"[Consum] Deduplicated {duplicates} products within batch "
                f"(kept {len(seen)} unique by constraint)"
            )
        return list(seen.values())

    async def _upsert_batch(self, rows: list[dict[str, Any]]):
        if not rows:
            return
        try:
            await db.supabase_execute(
                db.supabase.table("products").upsert(
                    rows,
                    on_conflict="supermarket_id, name, unit_amount, unit",
                )
            )
            logger.info(f"[Consum] Upserted batch of {len(rows)} products")
        except Exception as exc:
            logger.error(f"[Consum] Error upserting batch: {exc}")
