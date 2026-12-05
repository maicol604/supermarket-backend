import re

BRANDS = [
    "hacendado",
    "el poblet",
    "consum",
    "coca-cola",
    "pepsi",
    "gallo",
    "arbon",
]

UNIT_MAP = {
    "l": "l",
    "litro": "l",
    "litros": "l",
    "ml": "ml",
    "mililitro": "ml",
    "mililitros": "ml",
    "cl": "cl",
    "centilitro": "cl",
    "centilitros": "cl",
    "g": "g",
    "gr": "g",
    "gramo": "g",
    "gramos": "g",
    "kg": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "kilogramo": "kg",
    "ud": "ud",
    "unidad": "ud",
    "unidades": "ud",
    "u": "ud",
    "u.": "ud",
}


def normalize_name(raw_name: str) -> str:
    name = raw_name.lower().strip()
    for brand in BRANDS:
        name = re.sub(rf"\b{re.escape(brand)}\b", "", name)
    name = re.sub(r"[^\w\s.]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def parse_unit(raw_unit: str) -> tuple[float | None, str | None]:
    if not raw_unit:
        return None, None

    raw = raw_unit.lower().strip().replace(",", ".")

    # Patrones tipo "6 x 33 cl"
    multi = re.compile(r"(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*([a-z]+)")
    m = multi.match(raw)
    if m:
        count = float(m.group(1))
        amount = float(m.group(2))
        unit = m.group(3)
        return count * amount, UNIT_MAP.get(unit, unit)

    # Patrones tipo "1 L", "500 g", "pack 6"
    simple = re.compile(r"(\d+(?:\.\d+)?)\s*([a-z]+)")
    m = simple.search(raw)
    if m:
        amount = float(m.group(1))
        unit = m.group(2)
        return amount, UNIT_MAP.get(unit, unit)

    return None, None


def parse_price(raw_price: str) -> float | None:
    if not raw_price:
        return None
    cleaned = raw_price.replace("€", "").replace("$", "").replace(",", ".").strip()
    # Extraer el primer número válido
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if match:
        try:
            return float(match.group(0))
        except ValueError:
            return None
    return None
