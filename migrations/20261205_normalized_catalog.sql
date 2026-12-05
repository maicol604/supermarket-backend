-- Apply after setup_db.sql. Safe to run again on an existing PostgreSQL database.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

CREATE TABLE IF NOT EXISTS canonical_categories (
    code TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    parent_code TEXT REFERENCES canonical_categories(code),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO canonical_categories (code, label, parent_code) VALUES
    ('produce', 'Fruta y verdura', NULL),
    ('produce.fruit', 'Fruta', 'produce'),
    ('produce.vegetable', 'Verdura', 'produce'),
    ('meat', 'Carnes', NULL),
    ('meat.poultry', 'Aves', 'meat'),
    ('meat.poultry.fresh', 'Aves frescas', 'meat.poultry'),
    ('meat.poultry.prepared', 'Aves preparadas', 'meat.poultry'),
    ('meat.red', 'Carne roja', 'meat'),
    ('meat.red.fresh', 'Carne roja fresca', 'meat.red'),
    ('meat.red.prepared', 'Carne roja preparada', 'meat.red'),
    ('meat.processed', 'Carne procesada', 'meat'),
    ('seafood', 'Pescado y marisco', NULL),
    ('seafood.fish', 'Pescado y marisco', 'seafood'),
    ('seafood.prepared', 'Pescado preparado', 'seafood'),
    ('dairy', 'Lácteos', NULL),
    ('dairy.milk', 'Leche', 'dairy'),
    ('dairy.yogurt', 'Yogures', 'dairy'),
    ('dairy.cheese', 'Quesos', 'dairy'),
    ('dairy.butter', 'Mantequilla y nata', 'dairy'),
    ('eggs', 'Huevos', NULL),
    ('bakery', 'Panadería', NULL),
    ('bakery.bread', 'Pan', 'bakery'),
    ('bakery.pastry', 'Bollería y pastelería', 'bakery'),
    ('pantry', 'Despensa', NULL),
    ('pantry.rice', 'Arroz', 'pantry'),
    ('pantry.pasta', 'Pasta', 'pantry'),
    ('pantry.legumes', 'Legumbres', 'pantry'),
    ('pantry.oil', 'Aceites', 'pantry'),
    ('pantry.sauce', 'Salsas y condimentos', 'pantry'),
    ('pantry.canned', 'Conservas', 'pantry'),
    ('beverages', 'Bebidas', NULL),
    ('beverages.water', 'Agua', 'beverages'),
    ('beverages.juice', 'Zumos', 'beverages'),
    ('beverages.soft_drink', 'Refrescos', 'beverages'),
    ('beverages.coffee', 'Café', 'beverages'),
    ('beverages.tea', 'Té e infusiones', 'beverages'),
    ('beverages.alcohol', 'Bebidas alcohólicas', 'beverages'),
    ('snacks', 'Aperitivos', NULL),
    ('snacks.chocolate', 'Chocolate y cacao', 'snacks'),
    ('snacks.chips', 'Aperitivos salados', 'snacks'),
    ('snacks.nuts', 'Frutos secos', 'snacks'),
    ('prepared_meals', 'Platos preparados', NULL),
    ('frozen', 'Congelados', NULL),
    ('pet', 'Mascotas', NULL),
    ('pet.food', 'Alimentación para mascotas', 'pet'),
    ('pet.food.cat', 'Comida para gatos', 'pet.food'),
    ('pet.food.dog', 'Comida para perros', 'pet.food'),
    ('pet.supplies', 'Accesorios para mascotas', 'pet'),
    ('household', 'Hogar', NULL),
    ('household.cleaning', 'Limpieza', 'household'),
    ('household.paper', 'Papel y celulosa', 'household'),
    ('personal_care', 'Higiene personal', NULL),
    ('baby', 'Bebé', NULL),
    ('baby.food', 'Alimentación infantil', 'baby'),
    ('other', 'Otros', NULL),
    ('other.unclassified', 'Sin clasificar', 'other')
ON CONFLICT (code) DO UPDATE SET
    label = EXCLUDED.label,
    parent_code = EXCLUDED.parent_code;

CREATE TABLE IF NOT EXISTS canonical_products (
    id BIGSERIAL PRIMARY KEY,
    canonical_name VARCHAR(500) NOT NULL,
    category_code TEXT NOT NULL REFERENCES canonical_categories(code),
    brand TEXT,
    gtin TEXT,
    attributes JSONB NOT NULL DEFAULT '{}'::JSONB,
    match_key TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE products
    ADD COLUMN IF NOT EXISTS canonical_name VARCHAR(500),
    ADD COLUMN IF NOT EXISTS data_provider TEXT NOT NULL DEFAULT 'retailer_public_source',
    ADD COLUMN IF NOT EXISTS provider_record_url TEXT,
    ADD COLUMN IF NOT EXISTS source_product_id TEXT,
    ADD COLUMN IF NOT EXISTS gtin TEXT,
    ADD COLUMN IF NOT EXISTS brand TEXT,
    ADD COLUMN IF NOT EXISTS canonical_amount NUMERIC(12,3),
    ADD COLUMN IF NOT EXISTS canonical_unit VARCHAR(10),
    ADD COLUMN IF NOT EXISTS canonical_product_id BIGINT REFERENCES canonical_products(id),
    ADD COLUMN IF NOT EXISTS canonical_category TEXT REFERENCES canonical_categories(code),
    ADD COLUMN IF NOT EXISTS classification_method VARCHAR(20) NOT NULL DEFAULT 'rules',
    ADD COLUMN IF NOT EXISTS classification_confidence NUMERIC(4,3) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS classification_version SMALLINT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ADD COLUMN IF NOT EXISTS source_payload JSONB NOT NULL DEFAULT '{}'::JSONB;

UPDATE products
SET canonical_name = name
WHERE canonical_name IS NULL;

UPDATE products
SET source_product_id = 'legacy:' || id::TEXT
WHERE source_product_id IS NULL;
ALTER TABLE products ALTER COLUMN source_product_id SET NOT NULL;
ALTER TABLE products
    DROP CONSTRAINT IF EXISTS products_supermarket_id_name_unit_amount_unit_key;
DROP INDEX IF EXISTS idx_products_source_identity;
CREATE UNIQUE INDEX idx_products_source_identity
    ON products (supermarket_id, source_product_id);
CREATE INDEX IF NOT EXISTS idx_products_canonical_category
    ON products (canonical_category);
CREATE INDEX IF NOT EXISTS idx_products_canonical_product
    ON products (canonical_product_id);
CREATE INDEX IF NOT EXISTS idx_products_gtin
    ON products (gtin)
    WHERE gtin IS NOT NULL;

CREATE TABLE IF NOT EXISTS price_observations (
    id BIGSERIAL PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    price NUMERIC(10,2) NOT NULL CHECK (price > 0),
    price_per_unit NUMERIC(10,4),
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    scrape_run_id BIGINT
);
CREATE INDEX IF NOT EXISTS idx_price_observations_product_time
    ON price_observations (product_id, observed_at DESC);

CREATE TABLE IF NOT EXISTS promotions (
    id BIGSERIAL PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    supermarket_id INTEGER NOT NULL REFERENCES supermarkets(id) ON DELETE CASCADE,
    source_promotion_id TEXT NOT NULL,
    data_provider TEXT NOT NULL DEFAULT 'retailer_public_source',
    provider_record_url TEXT,
    promotion_type VARCHAR(80) NOT NULL,
    description TEXT NOT NULL,
    price NUMERIC(10,2) CHECK (price > 0),
    previous_price NUMERIC(10,2) CHECK (previous_price > 0),
    starts_at TIMESTAMPTZ,
    ends_at TIMESTAMPTZ,
    source_payload JSONB NOT NULL DEFAULT '{}'::JSONB,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (ends_at IS NULL OR starts_at IS NULL OR ends_at >= starts_at)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_promotions_source_identity
    ON promotions (supermarket_id, source_promotion_id, product_id);
CREATE INDEX IF NOT EXISTS idx_promotions_active_dates
    ON promotions (is_active, starts_at, ends_at);

INSERT INTO supermarkets (name, base_url) VALUES
    ('Lidl', 'https://www.lidl.es'),
    ('ALDI', 'https://www.aldi.es')
ON CONFLICT (name) DO NOTHING;

CREATE OR REPLACE FUNCTION search_products(
    search_term TEXT,
    supermarket_id_filter INTEGER DEFAULT NULL,
    category_filter TEXT DEFAULT NULL,
    min_price_filter NUMERIC DEFAULT NULL,
    max_price_filter NUMERIC DEFAULT NULL,
    page_limit INTEGER DEFAULT 20,
    page_offset INTEGER DEFAULT 0
)
RETURNS TABLE(
    id BIGINT,
    supermarket_id INTEGER,
    name VARCHAR(500),
    raw_name VARCHAR(500),
    price NUMERIC,
    unit_amount NUMERIC,
    unit VARCHAR(10),
    price_per_unit NUMERIC,
    category VARCHAR(200),
    url VARCHAR(500),
    image_url VARCHAR(500),
    supermarket_name VARCHAR(50),
    scraped_at TIMESTAMPTZ
) AS $$
BEGIN
  RETURN QUERY
  SELECT
    p.id,
    p.supermarket_id,
    p.name,
    p.raw_name,
    p.price,
    p.unit_amount,
    p.unit,
    p.price_per_unit,
    p.category,
    p.url,
    p.image_url,
    s.name AS supermarket_name,
    p.scraped_at
  FROM products p
  JOIN supermarkets s ON p.supermarket_id = s.id
  WHERE (unaccent(LOWER(p.name)) LIKE unaccent(LOWER('%' || search_term || '%'))
         OR unaccent(LOWER(p.raw_name)) LIKE unaccent(LOWER('%' || search_term || '%')))
    AND (supermarket_id_filter IS NULL OR p.supermarket_id = supermarket_id_filter)
    AND (category_filter IS NULL
         OR p.canonical_category = category_filter
         OR p.canonical_category LIKE category_filter || '.%')
    AND (min_price_filter IS NULL OR p.price >= min_price_filter)
    AND (max_price_filter IS NULL OR p.price <= max_price_filter)
  ORDER BY
    CASE WHEN p.canonical_category LIKE 'pet.food.%' THEN 2 ELSE 0 END,
    CASE WHEN unaccent(LOWER(p.name)) LIKE unaccent(LOWER(search_term || '%'))
         THEN 0 ELSE 1 END,
    similarity(unaccent(LOWER(p.name)), unaccent(LOWER(search_term))) DESC,
    p.price_per_unit ASC NULLS LAST,
    p.name ASC
  LIMIT page_limit OFFSET page_offset;
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION count_search_products(
    search_term TEXT,
    supermarket_id_filter INTEGER DEFAULT NULL,
    category_filter TEXT DEFAULT NULL,
    min_price_filter NUMERIC DEFAULT NULL,
    max_price_filter NUMERIC DEFAULT NULL
)
RETURNS INTEGER AS $$
DECLARE
    total INTEGER;
BEGIN
    SELECT COUNT(*) INTO total
    FROM products p
    WHERE (unaccent(LOWER(p.name)) LIKE unaccent(LOWER('%' || search_term || '%'))
           OR unaccent(LOWER(p.raw_name)) LIKE unaccent(LOWER('%' || search_term || '%')))
      AND (supermarket_id_filter IS NULL OR p.supermarket_id = supermarket_id_filter)
      AND (category_filter IS NULL
           OR p.canonical_category = category_filter
           OR p.canonical_category LIKE category_filter || '.%')
      AND (min_price_filter IS NULL OR p.price >= min_price_filter)
      AND (max_price_filter IS NULL OR p.price <= max_price_filter);
    RETURN total;
END;
$$ LANGUAGE plpgsql STABLE;
