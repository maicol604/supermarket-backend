import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from decimal import Decimal

from app import database as db
from app.catalog.classification import CLASSIFICATION_VERSION
from app.logger import get_logger
from app.utils.normalization import normalize_name, parse_price, parse_unit

logger = get_logger(__name__)

PRODUCT_COLUMNS = (
    "supermarket_id",
    "name",
    "raw_name",
    "canonical_name",
    "data_provider",
    "provider_record_url",
    "source_product_id",
    "gtin",
    "brand",
    "price",
    "unit_amount",
    "unit",
    "canonical_amount",
    "canonical_unit",
    "price_per_unit",
    "category",
    "canonical_category",
    "classification_method",
    "classification_confidence",
    "classification_version",
    "is_active",
    "last_seen_at",
    "source_payload",
    "url",
    "image_url",
)
NUMERIC_PRODUCT_COLUMNS = {
    "price",
    "unit_amount",
    "canonical_amount",
    "price_per_unit",
    "classification_confidence",
}


def _decimal(value):
    return Decimal(str(value)) if value is not None else None


def _datetime(value):
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def _json_text(value):
    return json.dumps(value or {}, ensure_ascii=False)


class BaseScraper(ABC):
    @abstractmethod
    async def scrape(self) -> int:
        """Ejecuta el scraping y devuelve el número de productos guardados."""
        pass

    def normalize_name(self, raw_name: str) -> str:
        return normalize_name(raw_name)

    def parse_unit(self, raw_unit: str) -> tuple[float | None, str | None]:
        return parse_unit(raw_unit)

    def parse_price(self, raw_price: str) -> float | None:
        return parse_price(raw_price)

    async def persist_catalog_batch(
        self,
        supermarket_id: int,
        rows: list[dict],
        promotions: list[dict] | None = None,
    ) -> None:
        """Upsert current listings and append their observed prices/promotions."""
        if not rows:
            return

        promotion_rows = [
            {
                **promotion,
                "_source_product_id": str(row["source_product_id"]),
                "data_provider": row.get("data_provider", "retailer_public_source"),
            }
            for row in rows
            if row.get("source_product_id") is not None
            for promotion in row.get("_promotions", [])
        ]
        promotion_rows.extend(promotions or [])
        product_rows = [
            {key: value for key, value in row.items() if key != "_promotions"}
            for row in rows
        ]
        source_ids = list(
            {
                str(row["source_product_id"])
                for row in product_rows
                if row.get("source_product_id") is not None
            }
        )
        if not source_ids:
            logger.warning(
                "Catalog rows were received without source IDs; persistence was skipped."
            )
            return

        placeholders = ", ".join(f"${index}" for index in range(1, len(PRODUCT_COLUMNS) + 1))
        update_columns = [
            column
            for column in PRODUCT_COLUMNS
            if column not in {"supermarket_id", "source_product_id"}
        ]
        updates = ", ".join(
            f"{column} = EXCLUDED.{column}" for column in update_columns
        )
        upsert_products = f"""
            INSERT INTO products ({", ".join(PRODUCT_COLUMNS)})
            VALUES ({placeholders})
            ON CONFLICT (supermarket_id, source_product_id)
            DO UPDATE SET {updates}
        """

        product_values = []
        for row in product_rows:
            values = []
            for column in PRODUCT_COLUMNS:
                value = row.get(column)
                if column == "classification_version":
                    value = value or CLASSIFICATION_VERSION
                elif column in NUMERIC_PRODUCT_COLUMNS:
                    value = _decimal(value)
                elif column == "last_seen_at":
                    value = _datetime(value)
                elif column == "source_payload":
                    value = _json_text(value)
                values.append(value)
            product_values.append(values)

        async with db.get_pool().acquire() as connection:
            async with connection.transaction():
                await connection.executemany(upsert_products, product_values)
                persisted = await connection.fetch(
                    """
                    SELECT id, source_product_id
                    FROM products
                    WHERE supermarket_id = $1
                      AND source_product_id = ANY($2::text[])
                    """,
                    supermarket_id,
                    source_ids,
                )
                product_ids = {
                    str(item["source_product_id"]): item["id"] for item in persisted
                }
                persisted_ids = list(product_ids.values())
                if persisted_ids:
                    await connection.execute(
                        """
                        UPDATE promotions
                        SET is_active = FALSE
                        WHERE product_id = ANY($1::bigint[])
                        """,
                        persisted_ids,
                    )

                observed_at = datetime.now(timezone.utc)
                observations = [
                    (
                        product_ids[str(row["source_product_id"])],
                        _decimal(row["price"]),
                        _decimal(row.get("price_per_unit")),
                        observed_at,
                    )
                    for row in product_rows
                    if str(row.get("source_product_id")) in product_ids
                ]
                if observations:
                    await connection.executemany(
                        """
                        INSERT INTO price_observations
                            (product_id, price, price_per_unit, observed_at)
                        VALUES ($1, $2, $3, $4)
                        """,
                        observations,
                    )

                await self._upsert_promotions(
                    connection,
                    supermarket_id,
                    promotion_rows,
                    product_ids,
                )

    async def _upsert_promotions(
        self,
        connection,
        supermarket_id: int,
        promotions: list[dict],
        product_ids: dict[str, int],
    ) -> None:
        if not promotions:
            return

        values = []
        for promotion in promotions:
            product_id = product_ids.get(
                str(promotion.get("_source_product_id", ""))
            )
            source_promotion_id = promotion.get("source_promotion_id")
            if product_id is None or source_promotion_id is None:
                logger.warning("Skipping a promotion without persisted identities.")
                continue
            values.append(
                (
                    product_id,
                    supermarket_id,
                    str(source_promotion_id),
                    promotion.get("data_provider", "retailer_public_source"),
                    promotion.get("provider_record_url"),
                    promotion["promotion_type"],
                    promotion["description"],
                    _decimal(promotion.get("price")),
                    _decimal(promotion.get("previous_price")),
                    _datetime(promotion.get("starts_at")),
                    _datetime(promotion.get("ends_at")),
                    _json_text(promotion.get("source_payload")),
                    _datetime(promotion.get("observed_at"))
                    or datetime.now(timezone.utc),
                )
            )
        if not values:
            return

        await connection.executemany(
            """
            INSERT INTO promotions (
                product_id, supermarket_id, source_promotion_id, data_provider,
                provider_record_url, promotion_type, description, price,
                previous_price, starts_at, ends_at, source_payload, observed_at,
                is_active
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, TRUE
            )
            ON CONFLICT (supermarket_id, source_promotion_id, product_id)
            DO UPDATE SET
                data_provider = EXCLUDED.data_provider,
                provider_record_url = EXCLUDED.provider_record_url,
                promotion_type = EXCLUDED.promotion_type,
                description = EXCLUDED.description,
                price = EXCLUDED.price,
                previous_price = EXCLUDED.previous_price,
                starts_at = EXCLUDED.starts_at,
                ends_at = EXCLUDED.ends_at,
                source_payload = EXCLUDED.source_payload,
                observed_at = EXCLUDED.observed_at,
                is_active = TRUE
            """,
            values,
        )
