from app.catalog.classification import (
    canonical_measure,
    classify_product,
    resolve_category_filter,
    search_category_order,
)


def test_poultry_fresh_is_separated_from_processed_poultry():
    fresh = classify_product("Pollo entero fresco", "Carnes")
    nuggets = classify_product("Nuggets de pollo", "Congelados")

    assert fresh.code == "meat.poultry.fresh"
    assert nuggets.code == "meat.poultry.prepared"
    assert fresh.confidence > nuggets.confidence


def test_source_categories_from_different_stores_do_not_change_product_class():
    consum = classify_product("Pollo entero fresco", "Aves")
    mercadona = classify_product("Pollo entero fresco", "Carne")

    assert consum == mercadona
    assert consum.code == "meat.poultry.fresh"


def test_pet_food_with_chicken_is_not_fresh_poultry():
    assignment = classify_product("Comida para gatos con sabor a pollo", "Mascotas")

    assert assignment.code == "pet.food.cat"


def test_product_identity_takes_precedence_over_inconsistent_store_department():
    apple = classify_product("Manzana Golden", "Verduras")
    milk = classify_product("Leche entera", "Bebidas")
    juice = classify_product("Zumo de naranja", "Frutas")

    assert apple.code == "produce.fruit"
    assert milk.code == "dairy.milk"
    assert juice.code == "beverages.juice"


def test_general_search_intent_orders_fresh_before_prepared_and_maps_aliases():
    assert search_category_order("pollo") == [
        "meat.poultry.fresh",
        "meat.poultry.prepared",
    ]
    assert resolve_category_filter("Aves") == "meat.poultry"


def test_unknown_product_stays_unclassified():
    assignment = classify_product("Producto sin señales")

    assert assignment.code == "other.unclassified"
    assert assignment.confidence == 0


def test_measure_converts_source_units_to_common_base():
    assert canonical_measure(1.5, "kg") == (1500.0, "g")
    assert canonical_measure(0.5, "l") == (500.0, "ml")
    assert canonical_measure(6, "ud") == (6.0, "ud")
