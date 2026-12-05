import hashlib
import re
import unicodedata
from dataclasses import dataclass


CLASSIFICATION_VERSION = 2

CANONICAL_CATEGORIES = (
    ("produce", "Fruta y verdura", None),
    ("produce.fruit", "Fruta", "produce"),
    ("produce.vegetable", "Verdura", "produce"),
    ("meat", "Carnes", None),
    ("meat.poultry", "Aves", "meat"),
    ("meat.poultry.fresh", "Aves frescas", "meat.poultry"),
    ("meat.poultry.prepared", "Aves preparadas", "meat.poultry"),
    ("meat.red", "Carne roja", "meat"),
    ("meat.red.fresh", "Carne roja fresca", "meat.red"),
    ("meat.red.prepared", "Carne roja preparada", "meat.red"),
    ("meat.processed", "Carne procesada", "meat"),
    ("seafood", "Pescado y marisco", None),
    ("seafood.fish", "Pescado", "seafood"),
    ("seafood.prepared", "Pescado preparado", "seafood"),
    ("dairy", "Lácteos", None),
    ("dairy.milk", "Leche", "dairy"),
    ("dairy.yogurt", "Yogur", "dairy"),
    ("dairy.cheese", "Queso", "dairy"),
    ("dairy.butter", "Mantequilla y nata", "dairy"),
    ("eggs", "Huevos", None),
    ("bakery", "Panadería", None),
    ("bakery.bread", "Pan", "bakery"),
    ("bakery.pastry", "Bollería y pastelería", "bakery"),
    ("pantry", "Despensa", None),
    ("pantry.rice", "Arroz", "pantry"),
    ("pantry.pasta", "Pasta", "pantry"),
    ("pantry.legumes", "Legumbres", "pantry"),
    ("pantry.oil", "Aceites", "pantry"),
    ("pantry.sauce", "Salsas y condimentos", "pantry"),
    ("pantry.canned", "Conservas", "pantry"),
    ("beverages", "Bebidas", None),
    ("beverages.water", "Agua", "beverages"),
    ("beverages.juice", "Zumos", "beverages"),
    ("beverages.soft_drink", "Refrescos", "beverages"),
    ("beverages.coffee", "Café", "beverages"),
    ("beverages.tea", "Té e infusiones", "beverages"),
    ("beverages.alcohol", "Bebidas alcohólicas", "beverages"),
    ("snacks", "Aperitivos", None),
    ("snacks.chocolate", "Chocolate y cacao", "snacks"),
    ("snacks.chips", "Patatas y aperitivos salados", "snacks"),
    ("snacks.nuts", "Frutos secos", "snacks"),
    ("prepared_meals", "Platos preparados", None),
    ("frozen", "Congelados", None),
    ("pet", "Mascotas", None),
    ("pet.food", "Alimentación para mascotas", "pet"),
    ("pet.food.cat", "Comida para gatos", "pet.food"),
    ("pet.food.dog", "Comida para perros", "pet.food"),
    ("pet.supplies", "Accesorios para mascotas", "pet"),
    ("household", "Hogar", None),
    ("household.cleaning", "Limpieza", "household"),
    ("household.paper", "Papel y celulosa", "household"),
    ("personal_care", "Higiene personal", None),
    ("baby", "Bebé", None),
    ("baby.food", "Alimentación infantil", "baby"),
    ("other", "Otros", None),
    ("other.unclassified", "Sin clasificar", "other"),
)
_CATEGORY_LABELS = {
    code: label for code, label, _ in CANONICAL_CATEGORIES
}


def _fold(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    return "".join(char for char in text if not unicodedata.combining(char)).lower()


@dataclass(frozen=True)
class CategoryAssignment:
    code: str
    confidence: float


_PET_ANIMAL = re.compile(r"\b(gat[oa]s?|perr[oa]s?|mascotas?)\b")
_PET_FOOD = re.compile(
    r"\b(pienso|comida|alimento|alimentacion|snacks?|premios?|pate|latas?)\b"
)
_PET_SUPPLIES = re.compile(
    r"\b(collar|correa|arena|arenero|juguete|cama|transportin|"
    r"antiparasitario|comedero|bebedero|rascador)\b"
)
_BABY_CONTEXT = re.compile(
    r"\b(bebe|infantil|lactante|potito|papilla|formula infantil)\b"
)
_POULTRY = re.compile(r"\b(pollo|pavo|ave|aves|gallina|codorniz)\b")
_POULTRY_CUT = re.compile(
    r"\b(pechugas?|muslos?|contramuslos?|alitas?|carcasa|carcasas)\b"
)
_POULTRY_PREPARED = re.compile(
    r"\b(nuggets?|empanad[oa]s?|rebozad[oa]s?|fingers?|croquetas?|"
    r"hamburguesas?|albondigas?|salchichas?|fiambre|lonchas|caldo|sopa|"
    r"precocinad[oa]s?|list[oa]s para cocinar|asado|asada|cocido|cocida|"
    r"frito|frita|marinado|marinada|adobado|adobada|relleno|rellena|"
    r"en salsa|con arroz|con pasta|con verduras|mortadela|frankfurt)\b"
)
_POULTRY_FRESH = re.compile(
    r"\b(fresco|fresca|frescos|frescas|entero|entera|crudo|cruda|"
    r"troceado|troceada|filete|filetes)\b"
)
_RED_MEAT = re.compile(
    r"\b(ternera|vacuno|buey|cerdo|cochinillo|cordero|cabrito|conejo|"
    r"carne roja|carne picada)\b"
)
_PROCESSED_MEAT = re.compile(
    r"\b(jamon|paleta|embutido|chorizo|fuet|salami|salchichon|"
    r"longaniza|beicon|bacon|panceta|fiambre|mortadela|salchicha)\b"
)
_SEAFOOD = re.compile(
    r"\b(pescado|salmon|merluza|atun|bonito|bacalao|sardina|sardinas|"
    r"anchoa|anchoas|gamba|gambas|langostino|langostinos|marisco|"
    r"pulpo|calamar|sepia|mejillon|mejillones)\b"
)
_SEAFOOD_PREPARED = re.compile(
    r"\b(surimi|palitos?|empanad[oa]s?|rebozad[oa]s?|croquetas?|"
    r"precocinad[oa]s?)\b"
)
_CATEGORY_RULES: tuple[tuple[str, re.Pattern[str], float], ...] = (
    (
        "baby.food",
        re.compile(r"\b(potito|papilla|leche infantil|formula infantil)\b"),
        0.96,
    ),
    (
        "beverages.juice",
        re.compile(r"\b(zumo|zumos|jugo|jugos|nectar|nectares)\b"),
        0.94,
    ),
    (
        "beverages.soft_drink",
        re.compile(r"\b(refresco|refrescos|cola|tonica|gaseosa|bebida energetica)\b"),
        0.92,
    ),
    (
        "beverages.water",
        re.compile(r"\b(agua mineral|agua con gas|agua sin gas)\b"),
        0.92,
    ),
    (
        "beverages.coffee",
        re.compile(r"\b(cafe|cafes|capsulas de cafe)\b"),
        0.92,
    ),
    (
        "beverages.tea",
        re.compile(r"\b(te|infusion|infusiones|manzanilla)\b"),
        0.9,
    ),
    (
        "beverages.alcohol",
        re.compile(r"\b(vino|cerveza|sidra|licor|whisky|ginebra|ron)\b"),
        0.9,
    ),
    (
        "pantry.sauce",
        re.compile(
            r"\b(salsa|tomate frito|ketchup|mayonesa|mostaza|vinagre|"
            r"caldo|pastilla de caldo|especias|condimento)\b"
        ),
        0.9,
    ),
    (
        "pantry.canned",
        re.compile(r"\b(conserva|conservas|enlatado|enlatada|lata de)\b"),
        0.88,
    ),
    (
        "pantry.pasta",
        re.compile(r"\b(pasta|macarron|espagueti|fideo|fideos|canelones|lasana)\b"),
        0.9,
    ),
    ("pantry.rice", re.compile(r"\b(arroz|risotto)\b"), 0.9),
    (
        "pantry.legumes",
        re.compile(r"\b(lenteja|lentejas|garbanzo|garbanzos|alubia|alubias)\b"),
        0.9,
    ),
    (
        "pantry.oil",
        re.compile(r"\b(aceite|aceites|aceite de oliva|aceite de girasol)\b"),
        0.9,
    ),
    (
        "dairy.cheese",
        re.compile(r"\b(queso|quesos|requeson|mozzarella|mascarpone)\b"),
        0.92,
    ),
    (
        "dairy.yogurt",
        re.compile(r"\b(yogur|yogures|yoghurt|yogurt)\b"),
        0.92,
    ),
    (
        "dairy.butter",
        re.compile(r"\b(mantequilla|nata|crema de leche)\b"),
        0.9,
    ),
    ("dairy.milk", re.compile(r"\b(leche|bebida lactea)\b"), 0.9),
    ("eggs", re.compile(r"\b(huevo|huevos|huevo liquido)\b"), 0.9),
    (
        "bakery.pastry",
        re.compile(
            r"\b(bolleria|croissant|cruasan|magdalena|magdalenas|"
            r"bizcocho|pastel|tarta|donut|roscon)\b"
        ),
        0.9,
    ),
    (
        "bakery.bread",
        re.compile(r"\b(pan|barra|hogaza|baguette|panecillo|molde)\b"),
        0.88,
    ),
    (
        "snacks.chocolate",
        re.compile(r"\b(chocolate|cacao|bombon|bombones|tableta)\b"),
        0.9,
    ),
    (
        "snacks.chips",
        re.compile(r"\b(patatas fritas|aperitivo|aperitivos|nachos|snack salado)\b"),
        0.88,
    ),
    (
        "snacks.nuts",
        re.compile(r"\b(frutos secos|almendra|almendras|nueces|cacahuete|pistacho)\b"),
        0.9,
    ),
    (
        "produce.fruit",
        re.compile(
            r"\b(fruta|frutas|manzana|pera|naranja|platano|uva|fresa|"
            r"limon|mandarina|melocoton|kiwi|sandia|melon|pina|ciruela)\b"
        ),
        0.9,
    ),
    (
        "produce.vegetable",
        re.compile(
            r"\b(verdura|verduras|hortaliza|tomate|cebolla|lechuga|"
            r"zanahoria|patata|pimiento|calabacin|berenjena|brocoli|"
            r"coliflor|espinaca|ajo|pepino)\b"
        ),
        0.9,
    ),
    (
        "household.cleaning",
        re.compile(
            r"\b(detergente|limpiador|limpieza|lavavajillas|lejia|"
            r"suavizante|desinfectante|fregasuelos)\b"
        ),
        0.9,
    ),
    (
        "household.paper",
        re.compile(r"\b(papel higienico|papel de cocina|servilletas|panuelos)\b"),
        0.9,
    ),
    (
        "personal_care",
        re.compile(
            r"\b(champu|gel de bano|desodorante|pasta de dientes|"
            r"dentifrico|crema hidratante|compresa|panal adulto)\b"
        ),
        0.86,
    ),
    (
        "prepared_meals",
        re.compile(
            r"\b(plato preparado|comida preparada|pizza|lasana preparada|"
            r"ensalada|ensaladilla|tortilla preparada|listo para comer|"
            r"bocadillo|sandwich|sopa|crema)\b"
        ),
        0.86,
    ),
)

_SOURCE_CATEGORY_ALIASES = (
    (re.compile(r"\b(aves|ave|volateria)\b"), "meat.poultry"),
    (re.compile(r"\b(carne|carnes|charcuteria)\b"), "meat"),
    (re.compile(r"\b(pescado|pescados|marisco)\b"), "seafood"),
    (re.compile(r"\b(fruta|frutas)\b"), "produce.fruit"),
    (re.compile(r"\b(verdura|verduras|hortalizas)\b"), "produce.vegetable"),
    (re.compile(r"\b(lacteos|refrigerados)\b"), "dairy"),
    (re.compile(r"\b(bebidas|refrescos)\b"), "beverages"),
    (re.compile(r"\b(despensa|alimentacion seca)\b"), "pantry"),
    (re.compile(r"\b(congelados|congelado)\b"), "frozen"),
    (re.compile(r"\b(mascotas|animales)\b"), "pet.food"),
    (re.compile(r"\b(limpieza|hogar)\b"), "household"),
    (re.compile(r"\b(panaderia|pan)\b"), "bakery"),
)

_CATEGORY_FILTER_ALIASES = {
    "aves": "meat.poultry",
    "ave": "meat.poultry",
    "pollo": "meat.poultry",
    "pavo": "meat.poultry",
    "carnes": "meat",
    "carne": "meat",
    "fruta": "produce.fruit",
    "frutas": "produce.fruit",
    "verdura": "produce.vegetable",
    "verduras": "produce.vegetable",
    "lacteos": "dairy",
    "lacteo": "dairy",
    "pescado": "seafood",
    "pescados": "seafood",
    "marisco": "seafood",
    "bebidas": "beverages",
    "mascotas": "pet.food",
    "congelados": "frozen",
    "panaderia": "bakery",
    "despensa": "pantry",
    "higiene personal": "personal_care",
    "limpieza": "household.cleaning",
    "hogar": "household",
}


def classify_product(
    name: str,
    source_category: str | None = None,
    description: str | None = None,
) -> CategoryAssignment:
    """Clasifica el producto por su identidad; usa la categoría origen sólo como apoyo."""
    product_text = _fold(f"{name or ''} {description or ''}")
    source_text = _fold(source_category)
    combined = f"{product_text} {source_text}"

    pet_match = _PET_ANIMAL.search(combined)
    if pet_match or re.search(r"\b(mascotas|animales)\b", source_text):
        if _PET_SUPPLIES.search(combined):
            return CategoryAssignment("pet.supplies", 0.96)
        if re.search(r"\b(perr[oa]s?)\b", combined):
            return CategoryAssignment("pet.food.dog", 0.99)
        if re.search(r"\b(gat[oa]s?)\b", combined):
            return CategoryAssignment("pet.food.cat", 0.99)
        if _PET_FOOD.search(combined) or pet_match:
            return CategoryAssignment("pet.food", 0.94)

    if _BABY_CONTEXT.search(product_text):
        return CategoryAssignment("baby.food", 0.97)

    category_matches = []
    for code, pattern, confidence in _CATEGORY_RULES:
        match = pattern.search(product_text)
        if match:
            category_matches.append((match.start(), code, confidence))
    first_category = min(category_matches, default=None)

    poultry_match = _POULTRY.search(product_text)
    poultry_cut_match = _POULTRY_CUT.search(product_text)
    source_is_poultry = bool(re.search(r"\b(aves|ave|volateria)\b", source_text))
    seafood_match = _SEAFOOD.search(product_text)
    processed_meat_match = _PROCESSED_MEAT.search(product_text)
    red_meat_match = _RED_MEAT.search(product_text)
    protein_positions = [
        match.start()
        for match in (
            poultry_match,
            seafood_match,
            processed_meat_match,
            red_meat_match,
            poultry_cut_match if source_is_poultry else None,
        )
        if match is not None
    ]
    if first_category and (
        not protein_positions or first_category[0] < min(protein_positions)
    ):
        return CategoryAssignment(first_category[1], first_category[2])

    if poultry_match or (poultry_cut_match and source_is_poultry):
        if _POULTRY_PREPARED.search(product_text):
            return CategoryAssignment("meat.poultry.prepared", 0.98)
        if _POULTRY_FRESH.search(product_text) or poultry_cut_match:
            return CategoryAssignment("meat.poultry.fresh", 0.99)
        return CategoryAssignment("meat.poultry.fresh", 0.76)

    if seafood_match:
        if _SEAFOOD_PREPARED.search(product_text):
            return CategoryAssignment("seafood.prepared", 0.95)
        return CategoryAssignment("seafood.fish", 0.94)

    if processed_meat_match:
        return CategoryAssignment("meat.processed", 0.92)

    if red_meat_match:
        if _POULTRY_PREPARED.search(product_text):
            return CategoryAssignment("meat.red.prepared", 0.95)
        return CategoryAssignment("meat.red.fresh", 0.93)

    if first_category:
        return CategoryAssignment(first_category[1], first_category[2])

    if _POULTRY.search(combined) or _POULTRY_CUT.search(combined):
        if _POULTRY_PREPARED.search(combined):
            return CategoryAssignment("meat.poultry.prepared", 0.83)
        return CategoryAssignment("meat.poultry.fresh", 0.68)

    if _RED_MEAT.search(combined):
        return CategoryAssignment("meat.red.fresh", 0.66)

    if re.search(r"\b(hielo|congelado|congelada|ultracongelado)\b", combined):
        return CategoryAssignment("frozen", 0.82)

    for pattern, code in _SOURCE_CATEGORY_ALIASES:
        if pattern.search(source_text):
            return CategoryAssignment(code, 0.58)

    return CategoryAssignment("other.unclassified", 0.0)


def resolve_category_filter(value: str) -> str | None:
    normalized = _fold(value).strip()
    for code, label, _ in CANONICAL_CATEGORIES:
        if normalized in {code, _fold(label)}:
            return code
    return _CATEGORY_FILTER_ALIASES.get(normalized)


def category_label(code: str | None) -> str | None:
    return _CATEGORY_LABELS.get(code) if code else None


def search_category_order(query: str) -> list[str]:
    """Devuelve categorías con prioridad según el concepto que se está buscando."""
    assignment = classify_product(query)
    code = assignment.code
    if code == "meat.poultry.fresh":
        return ["meat.poultry.fresh", "meat.poultry.prepared"]
    if code == "meat.poultry.prepared":
        return ["meat.poultry.prepared", "meat.poultry.fresh"]
    if code == "meat.red.fresh":
        return ["meat.red.fresh", "meat.red.prepared", "meat.processed"]
    if code == "meat.red.prepared":
        return ["meat.red.prepared", "meat.red.fresh", "meat.processed"]
    if code == "other.unclassified":
        return []
    return [code]


def canonical_measure(
    amount: float | int | None, unit: str | None
) -> tuple[float | None, str | None]:
    """Convierte masa y volumen a gramos y mililitros, sin cambiar el dato origen."""
    if amount is None or not unit:
        return None, None

    normalized_unit = _fold(unit.strip().replace(".", ""))
    if normalized_unit in {"kg", "kilo", "kilos", "kilogramo", "kilogramos"}:
        return float(amount) * 1000, "g"
    if normalized_unit in {"g", "gr", "gramo", "gramos"}:
        return float(amount), "g"
    if normalized_unit in {"l", "litro", "litros"}:
        return float(amount) * 1000, "ml"
    if normalized_unit in {"ml", "mililitro", "mililitros"}:
        return float(amount), "ml"
    if normalized_unit in {"ud", "u", "unidad", "unidades"}:
        return float(amount), "ud"
    return None, None


def source_identity(
    supermarket: str,
    source_id: object,
    name: str,
    amount: float | None,
    unit: str | None,
) -> str:
    if source_id is not None and str(source_id).strip():
        return str(source_id).strip()
    identity = f"{supermarket}|{_fold(name)}|{amount}|{_fold(unit)}"
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return f"generated:{digest}"
