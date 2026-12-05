import httpx
import asyncio
from typing import Any
from .base import BaseScraper
from .adapters import adapt_mercadona_product
import app.database as db
from app.logger import get_logger

logger = get_logger(__name__)


class MercadonaScraper(BaseScraper):
    BASE_API = "https://tienda.mercadona.es/api"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }

    async def scrape(self) -> int:
        logger.info("[Mercadona] Starting scrape...")
        async with httpx.AsyncClient(
            headers=self.HEADERS, follow_redirects=True, timeout=30.0
        ) as client:
            # 1. Obtener categorías padre
            try:
                resp = await client.get(f"{self.BASE_API}/categories/?lang=es")
                resp.raise_for_status()
                data = resp.json()
                parent_categories = data.get("results", [])
                logger.info(f"[Mercadona] Found {len(parent_categories)} parent categories")
            except Exception as exc:
                logger.error(f"[Mercadona] Error fetching categories: {exc}")
                return 0

            total_products = 0
            for parent in parent_categories:
                parent_name = parent.get("name", "unknown")
                subcategories = parent.get("categories", [])
                logger.info(f"[Mercadona] Parent '{parent_name}' has {len(subcategories)} subcategories")

                for sub in subcategories:
                    sub_id = sub.get("id")
                    sub_name = sub.get("name", "unknown")
                    if not sub_id:
                        continue

                    try:
                        count = await self._scrape_subcategory(client, sub_id, sub_name)
                        total_products += count
                    except Exception as exc:
                        logger.error(f"[Mercadona] Error scraping subcategory '{sub_name}' ({sub_id}): {exc}")

                    # Delay ético entre peticiones
                    await asyncio.sleep(0.5)

            logger.info(f"[Mercadona] Finished. Total products processed: {total_products}")
            return total_products

    async def _scrape_subcategory(
        self, client: httpx.AsyncClient, sub_id: int, sub_name: str
    ) -> int:
        """
        Consulta una subcategoría. El endpoint devuelve items (hojas) con productos.
        """
        url = f"{self.BASE_API}/categories/{sub_id}/?lang=es"
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()

        # Si la API devuelve errors en lugar de datos, saltamos
        if "errors" in data:
            logger.warning(f"[Mercadona] Subcategory {sub_id} returned errors: {data['errors']}")
            return 0

        leaf_categories = data.get("categories", [])
        total = 0

        for leaf in leaf_categories:
            leaf_name = leaf.get("name", sub_name)
            products = leaf.get("products", [])
            if not products:
                continue

            # Adaptar y filtrar productos inválidos (sin nombre o sin precio)
            rows = []
            skipped = 0
            for p in products:
                adapted = adapt_mercadona_product(p, category_name=leaf_name)
                if adapted is not None:
                    rows.append(adapted)
                else:
                    skipped += 1

            if skipped:
                logger.warning(
                    f"[Mercadona] Skipped {skipped}/{len(products)} invalid products in '{leaf_name}'"
                )

            deduped = self._deduplicate_batch(rows)
            await self._upsert_batch(deduped)
            total += len(deduped)

        return total

    @staticmethod
    def _deduplicate_batch(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        PostgreSQL upsert falla si dentro del mismo batch hay filas que colisionan
        en la constraint UNIQUE (supermarket_id, name, unit_amount, unit).
        Agrupamos por esa clave y nos quedamos con el más barato.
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
                # Quedarse con el más barato (o el que tenga price_per_unit)
                if (row.get("price") or 0) < (existing.get("price") or float("inf")):
                    seen[key] = row
            else:
                seen[key] = row

        if duplicates:
            logger.warning(
                f"[Mercadona] Deduplicated {duplicates} products within batch "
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
            logger.info(f"[Mercadona] Upserted batch of {len(rows)} products")
        except Exception as exc:
            logger.error(f"[Mercadona] Error upserting batch: {exc}")
