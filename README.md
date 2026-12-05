# Comparador de Precios de Supermercados

API REST con **FastAPI** + scrapers de **Mercadona** (httpx) y **Consum** (Playwright) que almacenan productos en **Supabase (PostgreSQL)**. Incluye scheduler automático, búsqueda con `pg_trgm` y comparación de precios.

---

## 🏗️ Arquitectura

- **FastAPI**: endpoints públicos para productos, supermercados y estado del scraping.
- **Scrapers**: clases extensibles (`BaseScraper`) para cada supermercado.
- **Scheduler**: revisa `scrape_log` para no duplicar extracciones en 24h.
- **Base de datos**: Supabase (PostgreSQL) con tablas `supermarkets`, `products` y `scrape_log`.
- **Búsqueda difusa**: índice GIN con `pg_trgm` + función RPC opcional.

---

## 📋 Requisitos

- [Docker](https://docs.docker.com/get-docker/)
- [Docker Compose](https://docs.docker.com/compose/)
- Proyecto en [Supabase](https://supabase.com/) (o PostgreSQL propio)

---

## 🗄️ 1. Configurar la base de datos

Ejecuta el contenido de `setup_db.sql` en el SQL Editor de Supabase (o en tu PostgreSQL):

```bash
# Opción A: desde consola con psql
psql "postgres://user:pass@host:5432/db" -f setup_db.sql

# Opción B: copia y pega directamente en el SQL Editor de Supabase
```

Esto crea:
- Extensión `pg_trgm`
- Tablas: `supermarkets`, `products`, `scrape_log`
- Índices GIN para búsqueda difusa
- Función RPC `search_products` (opcional, para producción)
- Datos iniciales: Mercadona (id=1) y Consum (id=2)

---

## 🔑 2. Variables de entorno

Copia el ejemplo y rellena tus credenciales:

```bash
cp .env.example .env
```

`.env`:
```env
SUPABASE_URL=https://tuproyecto.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...
SCRAPE_INTERVAL_HOURS=24
```

> ⚠️ Usa la **Service Role Key** para escritura desde los scrapers y el scheduler.

---

## 🐳 3. Levantar con Docker Compose

```bash
# Construir imágenes y levantar servicios
docker-compose up --build -d

# Ver logs de la API
docker-compose logs -f api

# Ver logs del scheduler
docker-compose logs -f scheduler
```

Servicios expuestos:
- **API**: [http://localhost:8000](http://localhost:8000)
- **Docs interactivos**: [http://localhost:8000/docs](http://localhost:8000/docs)

### Parar todo
```bash
docker-compose down
```

---

## 🧪 Tests

Los tests corren con mocks (no necesitas Supabase real ni navegadores):

```bash
# Local (con venv)
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pytest tests/ -v

# O dentro de Docker
docker-compose run --rm api pytest tests/ -v
```

---

## 🕸️ Scrapers

### Mercadona
- **Tecnología**: `httpx` async
- **Estrategia**: recorre categorías vía API pública y pagina resultados
- **Almacenamiento**: upsert en bloque en `products`

### Consum
- **Tecnología**: Playwright (headless Chromium)
- **Estrategia**: navegación real por categorías + scroll infinito
- **Ejecución**: el scheduler lo lanza en un thread separado para no bloquear el loop async

### Scheduler
- Se ejecuta automáticamente cada hora en el contenedor `scheduler`.
- Consulta `scrape_log` para saber si el último scrape exitoso fue hace más de `SCRAPE_INTERVAL_HOURS`.
- Si corresponde, lanza el scraper y guarda el resultado (`success`/`failed` + conteo).

---

## 📡 Endpoints principales

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/health` | Healthcheck |
| GET | `/api/supermarkets` | Listar supermercados |
| GET | `/api/products` | Buscar y filtrar productos |
| GET | `/api/compare` | Comparar un producto por nombre/unidad |
| GET | `/api/scraping/last` | Últimas ejecuciones de scraping |

### Ejemplos

```bash
# Buscar productos
curl "http://localhost:8000/api/products?q=leche&supermarket_id=1&limit=10"

# Comparar precios de 1L de leche
curl "http://localhost:8000/api/compare?name=leche&amount=1&unit=l"
```

---

## 📁 Estructura del proyecto

```
.
├── app/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings Pydantic
│   ├── database.py          # Cliente Supabase + helper async
│   ├── models.py            # Schemas Pydantic
│   ├── routers/
│   │   ├── products.py      # Endpoints de productos
│   │   ├── supermarkets.py  # Endpoints de supermercados
│   │   └── scraping.py      # Estado del scraping
│   └── utils/
│       ├── normalization.py # Limpieza de textos y unidades
│       └── fuzzy.py         # Helpers de similitud
├── scrapers/
│   ├── base.py              # Clase abstracta BaseScraper
│   ├── mercadona.py         # Scraper Mercadona (httpx)
│   └── consum.py            # Scraper Consum (Playwright)
├── scheduler.py             # Orquestador de scraping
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
- **VPS propio**: `docker-compose up -d` + un reverse proxy (nginx/traefik).

> **Nota Playwright**: la imagen Docker ya incluye Chromium y sus dependencias gracias a `playwright install --with-deps chromium`.

---

## 📝 Notas

- Los scrapers respetan un *delay ético* entre peticiones (0.5s–1s).
- El `scheduler` evita ejecuciones duplicadas gracias a `scrape_log`.
- Para añadir un nuevo supermercado: crea un módulo en `scrapers/`, extiende `BaseScraper`, añade la fila en `supermarkets` e inclúyelo en `scheduler.py`.

---

## 📄 Licencia

MIT
