"""Adaptador de productos crudos de Mercadona al schema de la base de datos."""
from typing import Optional
from app.utils.normalization import normalize_name


def adapt_mercadona_product(raw_product: dict, category_name: Optional[str] = None) -> Optional[dict]:
    """
    Transforma un producto crudo de la API de Mercadona en un dict
    compatible con la tabla `products`.

    Args:
        raw_product: dict tal como viene de la API de Mercadona.
        category_name: nombre de la subcategoría hoja (ej. "Aceite de oliva").

    Returns:
        dict listo para upsert en Supabase, o None si el producto es inválido.
    """
    display_name = raw_product.get("display_name") or ""
    display_name = str(display_name).strip()

    # Productos sin nombre son inútiles y rompen constraints
    if not display_name:
        return None

    packaging = raw_product.get("packaging") or ""
    packaging = str(packaging).strip()

    # Incluir packaging en el nombre para diferenciar presentaciones
    if packaging and packaging.lower() not in display_name.lower():
        raw_name = f"{display_name} ({packaging})"
    else:
        raw_name = display_name

    price_instr = raw_product.get("price_instructions") or {}

    # Precio total del producto — obligatorio en BD
    price = _parse_float(price_instr.get("unit_price"))
    if price is None:
        return None

    # Cantidad y unidad
    unit_amount = price_instr.get("unit_size")
    if unit_amount is not None:
        try:
            unit_amount = float(unit_amount)
        except (ValueError, TypeError):
            unit_amount = None

    unit = price_instr.get("size_format")
    if unit:
        unit = str(unit).lower().strip()

    # Precio por unidad de referencia (ej. €/L)
    price_per_unit = _parse_float(price_instr.get("reference_price"))

    # URL del producto
    url = raw_product.get("share_url") or raw_product.get("url")
    if not url:
        product_id = raw_product.get("id")
        slug = raw_product.get("slug", "")
        if product_id:
            url = f"https://tienda.mercadona.es/product/{product_id}/{slug}"

    # Imagen del producto
    image_url = raw_product.get("thumbnail")

    return {
        "supermarket_id": 1,
        "name": normalize_name(raw_name),
        "raw_name": raw_name,
        "price": price,
        "unit_amount": unit_amount,
        "unit": unit,
        "price_per_unit": price_per_unit,
        "category": category_name,
        "url": url,
        "image_url": image_url,
    }


def _parse_float(value) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        return None
