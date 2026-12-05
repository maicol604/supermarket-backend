-- Extensiones necesarias
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Supermercados
CREATE TABLE supermarkets (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    base_url VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO supermarkets (name, base_url) VALUES 
    ('Mercadona', 'https://tienda.mercadona.es'),
    ('Consum', 'https://tienda.consum.es');

-- Productos
CREATE TABLE products (
    id BIGSERIAL PRIMARY KEY,
    supermarket_id INTEGER NOT NULL REFERENCES supermarkets(id) ON DELETE CASCADE,
    name VARCHAR(500) NOT NULL,
    raw_name VARCHAR(500),
    price NUMERIC(10,2) NOT NULL,
    unit_amount NUMERIC(10,3),
    unit VARCHAR(10),
    price_per_unit NUMERIC(10,4),
    category VARCHAR(200),
    url VARCHAR(500),
    image_url VARCHAR(500),
    scraped_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(supermarket_id, name, unit_amount, unit)
);

CREATE INDEX idx_products_supermarket ON products(supermarket_id);
CREATE INDEX idx_products_name ON products(name);
CREATE INDEX idx_products_name_trgm ON products USING GIN (name gin_trgm_ops);

-- Registro de ejecuciones de scraping
CREATE TABLE scrape_log (
    id SERIAL PRIMARY KEY,
    supermarket_id INTEGER NOT NULL REFERENCES supermarkets(id) ON DELETE CASCADE,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'running',
    products_scraped INTEGER DEFAULT 0,
    error_message TEXT
);

CREATE INDEX idx_scrape_log_supermarket_id ON scrape_log(supermarket_id);
CREATE INDEX idx_scrape_log_started_at ON scrape_log(started_at);

-- Función RPC para contar resultados de búsqueda (usada por la API para paginación)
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
      AND (category_filter IS NULL OR p.category ILIKE '%' || category_filter || '%')
      AND (min_price_filter IS NULL OR p.price >= min_price_filter)
      AND (max_price_filter IS NULL OR p.price <= max_price_filter);
    RETURN total;
END;
$$ LANGUAGE plpgsql STABLE;

-- Función RPC para búsqueda con ordenamiento por prefijo + alfabético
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
    AND (category_filter IS NULL OR p.category ILIKE '%' || category_filter || '%')
    AND (min_price_filter IS NULL OR p.price >= min_price_filter)
    AND (max_price_filter IS NULL OR p.price <= max_price_filter)
  ORDER BY 
    CASE WHEN unaccent(LOWER(p.name)) LIKE unaccent(LOWER(search_term || '%')) THEN 0 ELSE 1 END,
    p.name ASC
  LIMIT page_limit OFFSET page_offset;
END;
$$ LANGUAGE plpgsql STABLE;

-- Función RPC para búsqueda por prefijo con unaccent (usada por el bot)
CREATE OR REPLACE FUNCTION search_products_prefix(search_term TEXT, result_limit INTEGER DEFAULT 10)
RETURNS TABLE(
    id BIGINT,
    supermarket_id INTEGER,
    name VARCHAR(500),
    raw_name VARCHAR(500),
    price NUMERIC,
    unit_amount NUMERIC,
    unit VARCHAR(10),
    price_per_unit NUMERIC,
    image_url VARCHAR(500),
    supermarket_name VARCHAR(50)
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
    p.image_url,
    s.name AS supermarket_name
  FROM products p
  JOIN supermarkets s ON p.supermarket_id = s.id
  WHERE unaccent(LOWER(p.name)) LIKE unaccent(LOWER(search_term || '%'))
  ORDER BY p.supermarket_id ASC, p.price_per_unit ASC NULLS LAST
  LIMIT result_limit;
END;
$$ LANGUAGE plpgsql STABLE;
