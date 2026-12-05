# Comparador de Precios de Supermercados

API REST determinista con **FastAPI** y scrapers HTTP de **Mercadona** y **Consum**, con almacenamiento directo en **PostgreSQL**. Incluye clasificación común, historial de precios y promociones.

---

## 🏗️ Arquitectura

- **FastAPI**: endpoints públicos para productos, supermercados y estado del scraping.
- **Scrapers**: clases extensibles (`BaseScraper`) para cada supermercado.
- **Scheduler**: revisa `scrape_log` y actualiza cada 168 horas por defecto.
- **Base de datos**: PostgreSQL con productos de origen, productos canónicos, observaciones de precio y promociones.
- **Búsqueda difusa**: índice GIN con `pg_trgm` + función RPC opcional.

---

## 📋 Requisitos

- [Docker](https://docs.docker.com/get-docker/)
- [Docker Compose](https://docs.docker.com/compose/)
- Docker Compose

---

## 🗄️ 1. Configurar la base de datos

En Docker Compose, el esquema se carga automáticamente al crear el volumen de PostgreSQL por primera vez. Para inicializar manualmente una base PostgreSQL existente, ejecuta `setup_db.sql` y después `migrations/20261205_normalized_catalog.sql`:

```bash
# Opción A: desde consola con psql
psql "postgres://user:pass@host:5432/db" -f setup_db.sql
psql "postgres://user:pass@host:5432/db" -f migrations/20261205_normalized_catalog.sql

```

Esto crea:
- Extensión `pg_trgm`
- Tablas: `supermarkets`, `products`, `scrape_log`, `canonical_categories`,
  `canonical_products`, `price_observations` y `promotions`
- Índices GIN para búsqueda difusa
- Función RPC `search_products` (opcional, para producción)
- Tiendas iniciales: Mercadona, Consum, Lidl y ALDI (no dependas de IDs fijos fuera de los adaptadores actuales)

---

## 🐳 Arranque local (un comando)

```bash
python scripts/start_local.py
```

La primera vez genera credenciales aleatorias de desarrollo en `.env` y luego
construye e inicia los servicios con Docker Compose. Las siguientes ejecuciones
reutilizan esas credenciales. `.env` está ignorado por Git; no uses estas claves
locales en producción.

Para ver los logs:
```bash
# Ver logs de la API
docker compose logs -f api

# Ver logs del scheduler
docker compose logs -f scheduler
```

Servicios expuestos:
- **API**: [http://localhost:8000](http://localhost:8000)
- **Docs interactivos**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **PostgreSQL**: `localhost:5433` (solo enlazado a loopback)

El stack contiene PostgreSQL, la API y el scheduler; no inicia Supabase, PostgREST
ni un gateway Nginx. PostgreSQL usa `postgres:16-alpine` y persiste en el volumen
`postgres_data`. Los scripts de inicialización solo se ejecutan cuando ese volumen está vacío.
Para aplicar la migración a una base ya inicializada:

```bash
docker compose exec -T postgres psql -U supermarket -d supermarket \
  -f /docker-entrypoint-initdb.d/20-catalog.sql
```

`docker compose down` conserva el volumen. No uses `docker compose down -v` salvo
que quieras borrar deliberadamente todos los datos locales.

### Parar todo
```bash
docker compose down
```

---

## 🧪 Tests

Los tests corren con mocks (no necesitas una base PostgreSQL activa ni navegadores):

```bash
# Local (con venv)
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pytest tests/ -v

# O dentro de Docker
docker compose run --rm api pytest tests/ -v
```

---

## 🕸️ Scrapers

### Mercadona
- **Tecnología**: `httpx` async
- **Estrategia**: recorre categorías vía endpoint JSON de la tienda
- **Almacenamiento**: upsert en bloque en `products`

### Consum
- **Tecnología**: `httpx` async
- **Estrategia**: API JSON paginada; conserva EAN, categorías, payload y ofertas
- **Almacenamiento**: upsert del producto y registro de precio/promoción

### Scheduler
- Se ejecuta automáticamente cada hora en el contenedor `scheduler`.
- Consulta `scrape_log` y lanza scraping si el último scrape exitoso fue hace más de `SCRAPE_INTERVAL_HOURS` (168 horas por defecto).
- Si corresponde, lanza el scraper y guarda el resultado (`success`/`failed` + conteo).

---

## 📡 Endpoints principales

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/health` | Healthcheck |
| GET | `/api/supermarkets` | Listar supermercados |
| GET | `/api/products` | Buscar en todos los supermercados; `supermarket_id` es opcional |
| GET | `/api/compare` | Comparar un producto por nombre/unidad |
| GET | `/api/promotions` | Listar promociones persistidas, con filtro por supermercado |
| GET | `/api/scraping/last` | Últimas ejecuciones de scraping |

### Ejemplos

```bash
# Busca en todos los supermercados; los frescos se priorizan sobre preparados
curl "http://localhost:8000/api/products?q=pollo"

# Limita la búsqueda a un supermercado concreto
curl "http://localhost:8000/api/products?q=leche&supermarket_id=1&limit=10"

# Filtra por código canónico o alias (por ejemplo, meat.poultry o Aves)
curl "http://localhost:8000/api/products?category=meat.poultry"

# Comparar precios de 1L de leche
curl "http://localhost:8000/api/compare?name=leche&amount=1&unit=l"
```

En la respuesta, `category` es la etiqueta canónica común y `canonical_category`
su código; `source_category` conserva la etiqueta original de cada supermercado.
La búsqueda y el filtro `category` usan la categoría canónica. La clasificación
prioriza el nombre y la descripción del producto sobre el departamento elegido
por cada tienda.

---

## 📁 Estructura del proyecto

```
.
├── app/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings Pydantic
│   ├── database.py          # Pool asyncpg y consultas PostgreSQL
│   ├── models.py            # Schemas Pydantic
│   ├── catalog/             # Modelos canónicos y clasificación determinista
│   ├── routers/
│   │   ├── products.py      # Endpoints de productos
│   │   ├── promotions.py    # Endpoint de promociones
│   │   ├── supermarkets.py  # Endpoints de supermercados
│   │   └── scraping.py      # Estado del scraping
│   └── utils/
│       ├── normalization.py # Limpieza de textos y unidades
│       └── fuzzy.py         # Helpers de similitud
├── scrapers/
│   ├── base.py              # Clase abstracta BaseScraper
│   ├── adapters/            # Adaptadores de datos de cada origen
│   ├── mercadona.py         # Scraper Mercadona (httpx)
│   └── consum.py            # Scraper Consum (httpx)
├── scheduler.py             # Orquestador de scraping
├── migrations/              # Migraciones idempotentes
├── docs/architecture.md      # Propuesta y fuentes verificadas
├── scripts/                  # Generador de credenciales locales y utilidades SQL
├── tests/                   # Tests con pytest + mocks
├── setup_db.sql             # Schema SQL completo
├── Dockerfile               # Imagen Docker
├── docker-compose.yml       # Orquestación API + Scheduler
├── requirements.txt
└── README.md
```

---

## 🚀 Despliegue a producción

Opciones recomendadas:
- **Render / Railway / Fly.io**: usa el `Dockerfile` incluido.
- **Google Cloud Run**: despliega la API como servicio y el Scheduler como Cloud Run Job + Cloud Scheduler.
- **VPS propio**: `docker compose up -d` + un reverse proxy (nginx/traefik).

Los conectores de Lidl y ALDI aún no se ejecutan: consulta [la propuesta de arquitectura](docs/architecture.md) para fuentes, límites observados y siguientes pasos. La misma propuesta evalúa APIs de terceros y sus licencias/cobertura.

---

## 📝 Notas

- Los scrapers respetan un *delay ético* entre peticiones (0.5s–1s).
- El `scheduler` evita ejecuciones duplicadas gracias a `scrape_log`.
- Para añadir un nuevo supermercado: crea extractor y adaptador separados, mapea al modelo canónico, añade el registro en `supermarkets` y registra el conector en el scheduler.

---

## 📄 Licencia

MIT
