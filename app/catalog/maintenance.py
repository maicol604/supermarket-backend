import json
from decimal import Decimal

from app import database as db
from app.catalog.classification import (
    CANONICAL_CATEGORIES,
    CLASSIFICATION_VERSION,
    classify_product,
)


async def reclassify_existing_products() -> int:
    """Reclasifica una vez los productos ya guardados con la versión vigente."""
    async with db.get_pool().acquire() as connection:
        async with connection.transaction():
            await connection.execute(
                """
                CREATE TABLE IF NOT EXISTS canonical_categories (
                    code TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    parent_code TEXT REFERENCES canonical_categories(code),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            await connection.execute(
                """
                ALTER TABLE products
                ADD COLUMN IF NOT EXISTS classification_version SMALLINT
                NOT NULL DEFAULT 0
                """
            )
            await connection.executemany(
                """
                INSERT INTO canonical_categories (code, label, parent_code)
                VALUES ($1, $2, $3)
                ON CONFLICT (code) DO UPDATE
                SET label = EXCLUDED.label,
                    parent_code = EXCLUDED.parent_code
                """,
                CANONICAL_CATEGORIES,
            )
            rows = await connection.fetch(
                """
                SELECT id, name, raw_name, category, source_payload
                FROM products
                WHERE classification_version < $1
                  AND classification_method <> 'manual'
                ORDER BY id
                """,
                CLASSIFICATION_VERSION,
            )
            await connection.execute(
                """
                UPDATE products
                SET classification_version = $1
                WHERE classification_version < $1
                  AND classification_method = 'manual'
                """,
                CLASSIFICATION_VERSION,
            )
            updates = []
            for row in rows:
                payload = row["source_payload"]
                if isinstance(payload, str):
                    payload = json.loads(payload)
                payload = payload if isinstance(payload, dict) else {}
                product_data = payload.get("productData")
                product_data = product_data if isinstance(product_data, dict) else {}
                description = (
                    product_data.get("description")
                    or payload.get("description")
                    or payload.get("details")
                    or ""
                )
                assignment = classify_product(
                    row["raw_name"] or row["name"],
                    row["category"],
                    str(description),
                )
                updates.append(
                    (
                        assignment.code,
                        Decimal(str(assignment.confidence)),
                        CLASSIFICATION_VERSION,
                        row["id"],
                    )
                )
            if updates:
                await connection.executemany(
                    """
                    UPDATE products
                    SET canonical_category = $1,
                        classification_confidence = $2,
                        classification_method = 'rules',
                        classification_version = $3
                    WHERE id = $4
                    """,
                    updates,
                )
    return len(updates)
