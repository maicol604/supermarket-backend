"""Adaptador de productos crudos de Consum al schema de la base de datos."""
import re
import hashlib
import html
import json
from typing import Optional
from datetime import datetime, timezone
from app.catalog.classification import (
    CLASSIFICATION_VERSION,
    canonical_measure,
    classify_product,
    source_identity,
)
from app.utils.normalization import normalize_name, UNIT_MAP


def adapt_consum_product(raw_product: dict) -> Optional[dict]:
    """
    Transforma un producto crudo de la API REST de Consum en un dict
    compatible con la tabla `products`.

    Args:
        raw_product: dict tal como viene de la API de Consum.

    Returns:
        dict listo para persistir en PostgreSQL, o None si el producto es inválido.
    """
    product_data = raw_product.get("productData", {}) or {}
    price_data = raw_product.get("priceData", {}) or {}

    raw_name = product_data.get("name", "") or ""
    raw_name = str(raw_name).strip()

    if not raw_name:
        return None

    # Precio total
    prices = price_data.get("prices", [])
    price = None
    price_per_unit = None
    if prices:
        price = _parse_float(prices[0].get("value", {}).get("centAmount"))
        price_per_unit = _parse_float(prices[0].get("value", {}).get("centUnitAmount"))

    if price is None:
        return None

    # Cantidad y unidad desde description
    description = product_data.get("description", "") or ""
    unit_amount, unit = _parse_description(description)

    # URL
    url = product_data.get("url")

    # Imagen del producto (media[0].url es la principal, fallback a productData.imageURL)
    media = raw_product.get("media", []) or []
    image_url = None
    if media:
        image_url = media[0].get("url")
    if not image_url:
        image_url = product_data.get("imageURL")

    # Categoría
    categories = raw_product.get("categories", [])
    primary_category = next(
        (item for item in categories if item.get("type", 0) == 0),
        categories[0] if categories else None,
    )
    category = primary_category.get("name") if primary_category else None
    classification = classify_product(raw_name, category, description)
    canonical_amount, canonical_unit = canonical_measure(unit_amount, unit)
    promotions = []
    for offer in raw_product.get("offers", []) or []:
        promotion_id = offer.get("promotionId")
        if promotion_id is None:
            serialized = json.dumps(offer, sort_keys=True, ensure_ascii=False)
            promotion_id = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        promotions.append(
            {
                "source_promotion_id": str(promotion_id),
                "promotion_type": str(
                    offer.get("promotionType") or offer.get("shortDescription") or "offer"
                ),
                "description": _plain_text(
                    offer.get("longDescription")
                    or offer.get("shortDescription")
                    or offer.get("minDescription")
                    or "Oferta"
                ),
                "price": None,
                "previous_price": None,
                "starts_at": offer.get("from"),
                "ends_at": offer.get("to"),
                "source_payload": offer,
                "observed_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    return {
        "supermarket_id": 2,
        "name": normalize_name(raw_name),
        "raw_name": raw_name,
        "canonical_name": normalize_name(raw_name),
        "data_provider": "consum_web_api",
        "source_product_id": source_identity(
            "consum", raw_product.get("id"), raw_name, unit_amount, unit
        ),
        "gtin": str(raw_product["ean"]) if raw_product.get("ean") else None,
        "brand": _brand_name(product_data.get("brand")),
        "source_payload": raw_product,
        "price": price,
        "unit_amount": unit_amount,
        "unit": unit,
        "canonical_amount": canonical_amount,
        "canonical_unit": canonical_unit,
        "price_per_unit": price_per_unit,
        "category": category,
        "canonical_category": classification.code,
        "classification_method": "rules",
        "classification_confidence": classification.confidence,
        "classification_version": CLASSIFICATION_VERSION,
        "is_active": True,
        "last_seen_at": datetime.now(timezone.utc).isoformat(),
        "url": url,
        "image_url": image_url,
        "_promotions": promotions,
    }


def _brand_name(value) -> Optional[str]:
    if isinstance(value, dict):
        value = value.get("name")
    return str(value).strip() or None if value else None


def _plain_text(value: str) -> str:
    text = html.unescape(re.sub(r"<[^>]*>", " ", str(value)))
    return re.sub(r"\s+", " ", text).strip()


def _parse_float(value) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        return None


def _parse_description(description: str) -> tuple[Optional[float], Optional[str]]:
    """
    Extrae cantidad y unidad del campo description de Consum.
    Ejemplos:
      'Postre Sabor Trufa Pack de 2 Unidades 2 x 125 Gr' -> (250.0, 'g')
      'Tónica Zero Lata 0,33 L' -> (0.33, 'l')
      'Salchichas Wieners Queso 200 Gr' -> (200.0, 'g')
    """
    if not description:
        return None, None

    # Patrón al final del string: cantidad [x cantidad] unidad
    pattern = re.compile(
        r"(\d+(?:[,\.]\d+)?)\s*(?:x\s*(\d+(?:[,\.]\d+)?))?\s*(gr|g|kg|l|ml|cl|ud)\b",
        re.IGNORECASE,
    )
    match = pattern.search(description)
    if not match:
        return None, None

    if match.group(2):
        # Formato "8 x 120 Gr"
        count = float(match.group(1).replace(",", "."))
        amount = float(match.group(2).replace(",", "."))
        total_amount = count * amount
    else:
        total_amount = float(match.group(1).replace(",", "."))

    raw_unit = match.group(3).lower()
    normalized_unit = UNIT_MAP.get(raw_unit, raw_unit)

    return total_amount, normalized_unit
