"""Lógica de negocio para la lista de la compra y comparación de precios."""
from typing import Optional

from app.database import supabase, supabase_execute
from app.logger import get_logger

logger = get_logger(__name__)


async def search_products_prefix(query: str, limit: int = 10) -> list[dict]:
    """
    Busca productos cuyo nombre comience con la query (ignorando acentos).
    Usa la función RPC search_products_prefix si está disponible;
    si falla, hace fallback a ILIKE básico.
    Ordena por supermarket_id ASC, price_per_unit ASC.
    """
    q = query.strip()
    if not q:
        return []

    # Intentar RPC primero
    try:
        rpc_query = supabase.rpc(
            "search_products_prefix",
            {"search_term": q, "result_limit": limit},
        )
        resp = await supabase_execute(rpc_query)
        if resp.data:
            return resp.data
    except Exception as exc:
        logger.warning(f"RPC search_products_prefix falló, usando fallback: {exc}")

    # Fallback: ILIKE básico ordenado por supermercado y precio
    try:
        fallback_query = (
            supabase.table("products")
            .select("*, supermarkets(name)")
            .ilike("name", f"{q}%")
            .order("supermarket_id", desc=False)
            .order("price_per_unit", desc=False)
            .limit(limit)
        )
        resp = await supabase_execute(fallback_query)
        products = resp.data or []
        for p in products:
            sup = p.get("supermarkets")
            p["supermarket_name"] = sup.get("name") if isinstance(sup, dict) else sup
        return products
    except Exception as exc:
        logger.error(f"Error buscando '{query}': {exc}")
        return []


def group_by_supermarket(items: list[dict]) -> dict[str, list[dict]]:
    """Agrupa los productos por nombre de supermercado."""
    groups: dict[str, list[dict]] = {}
    for item in items:
        sm = item.get("supermarket_name", "Desconocido")
        groups.setdefault(sm, []).append(item)
    return groups


def format_shopping_list(items: list[dict]) -> str:
    """Formatea la lista de compras completa agrupada por supermercado."""
    if not items:
        return "🛒 Tu lista de compras está vacía."

    grouped = group_by_supermarket(items)
    total = sum(i.get("price", 0) for i in items)

    lines = ["🛍️ *Tu lista de compras*\n"]

    for sm_name, products in sorted(grouped.items()):
        lines.append(f"🏪 *{sm_name}*")
        sm_total = 0.0
        for p in products:
            price = p.get("price", 0)
            sm_total += price
            raw = p.get("raw_name") or p.get("name", "Producto")
            ppu = p.get("price_per_unit")
            unit = p.get("unit", "")
            amount = p.get("unit_amount")
            extra = ""
            if ppu and unit:
                extra = f" ({ppu:.2f}€/{unit})"
            elif amount and unit:
                extra = f" ({amount}{unit})"
            lines.append(f"  • {raw} — {price:.2f}€{extra}")
        lines.append(f"   Subtotal: {sm_total:.2f}€\n")

    lines.append(f"💰 *Total: {total:.2f}€*")
    if len(grouped) > 1:
        lines.append(f"📍 Debes ir a *{len(grouped)}* supermercados.")
    else:
        lines.append("📍 ¡Todo en un solo supermercado!")

    return "\n".join(lines)


def format_product_options(query: str, options: list[dict]) -> str:
    """Formatea el mensaje de opciones de producto para el usuario."""
    lines = [f'🔍 Resultados para "{query}":\n']
    for i, p in enumerate(options[:10], start=1):
        name = p.get("raw_name") or p.get("name", "Producto")
        price = p.get("price", 0)
        sm = p.get("supermarket_name", "?")
        ppu = p.get("price_per_unit")
        unit = p.get("unit", "")
        amount = p.get("unit_amount")
        has_image = "🖼️" if p.get("image_url") else ""
        extra = ""
        if ppu and unit:
            extra = f" ({ppu:.2f}€/{unit})"
        elif amount and unit:
            extra = f" ({amount}{unit})"
        lines.append(f"{i}. {name} — {price:.2f}€{extra} 🏪 {sm} {has_image}")
    lines.append("\n¿Cuál te interesa?")
    return "\n".join(lines)


def format_product_confirmation(product: dict) -> str:
    """Confirma que un producto fue guardado."""
    name = product.get("raw_name") or product.get("name", "Producto")
    price = product.get("price", 0)
    sm = product.get("supermarket_name", "?")
    ppu = product.get("price_per_unit")
    unit = product.get("unit", "")
    extra = ""
    if ppu and unit:
        extra = f" — {ppu:.2f}€/{unit}"
    return f"✅ *{name}* guardado ({price:.2f}€ en {sm}{extra})"
