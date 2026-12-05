# Propuesta: catálogo determinista y transversal

## Situación actual y cambios entregados

La API ya separa rutas, scrapers y adaptadores, pero `products` mezcla el anuncio de
una tienda con la identidad del producto. La clave actual
`(supermarket_id, name, unit_amount, unit)` tampoco identifica el mismo producto
entre tiendas, la categoría guardada es la categoría de origen y no existe histórico
de precios ni una tabla de promociones. La clasificación previa quitaba algunas
marcas del nombre, pero no asignaba una categoría común.

Esta iteración elimina la integración de Telegram/LLM, cambia la frecuencia de
actualización por defecto a 168 horas e incorpora:

- `app/catalog/models.py`: contratos Pydantic para productos normalizados,
  productos canónicos y promociones.
- `app/catalog/classification.py`: clasificación por reglas explicables y
  conversión de unidades a gramos, mililitros o unidades.
- Taxonomía jerárquica común para frescos, carnes preparadas, despensa, bebidas,
  lácteos, mascotas, hogar y otras familias; el departamento del proveedor no
  sustituye la identidad reconocida en el nombre/descripción.
- Adaptadores actuales Mercadona/Consum con identidad de origen, categoría común,
  confianza y cantidad canónica.
- Ingesta de observaciones semanales de precio y ofertas de Consum con su payload
  original.
- `migrations/20261205_normalized_catalog.sql`: tablas de taxonomía, productos
  canónicos, observaciones de precio y promociones; además de columnas de
  compatibilidad en `products`.
- `GET /api/promotions`: lectura paginada de promociones persistidas.
- Búsqueda `/api/products?q=...` en todas las tiendas por defecto; `supermarket_id`
  sólo restringe resultados cuando se proporciona.

El esquema es una transición compatible con la API existente. La siguiente mejora
de persistencia debe asignar `canonical_product_id` sólo cuando haya evidencia
suficiente; los anuncios no emparejados se mantienen consultables, pero no se deben
presentar como comparación equivalente.

## Flujo recomendado

```text
Extractor HTTP/HTML de cada tienda
        -> adaptador de origen (mantiene raw_name, source_id y payload)
        -> NormalizedProduct + CategoryAssignment + Promotion[]
        -> resolución de identidad (GTIN; después reglas exactas revisables)
        -> products / canonical_products / price_observations / promotions
        -> búsqueda y comparación por canonical_product_id
```

Separar el extractor del adaptador importa: el extractor entiende la API o el HTML
que cambia por supermercado; el adaptador sólo convierte campos de origen al
contrato común. Los datos brutos deben conservarse con fecha para poder corregir una
regla sin volver a depender del proveedor.

### Identidad y matching

1. Usar GTIN/EAN cuando esté presente y validado.
2. En su ausencia, comparar nombre normalizado, marca, formato y cantidad/unidad
   canónica; rechazar diferencias relevantes (fresco vs preparado, sabor, tipo de
   corte, formato).
3. En casos ambiguos guardar candidatos/confianza para revisión. No unir por
   similitud difusa solamente: “pollo entero” y “nuggets de pollo” no son
   comparables aunque compartan el término pollo.
4. Consultar por categoría canónica y ordenar primero productos frescos cuando el
   término sea genérico; luego preparados. Una categoría elegida por el usuario
   debe restringir la búsqueda, no cambiar la identidad del producto.

La taxonomía distingue productos frescos, preparados y usos indirectos. Por ejemplo,
`pollo entero fresco` se clasifica como `meat.poultry.fresh` aunque el proveedor lo
llame “Carnes” o “Aves”; nuggets son `meat.poultry.prepared`, y comida para gatos con
pollo es `pet.food.cat`, no pollo fresco. Al buscar “pollo”, el endpoint ordena esas
categorías semánticamente y deja comida para mascotas detrás. Las reglas de
identidad tienen precedencia sobre la categoría fuente; ésta sólo se usa como apoyo
si el texto del producto no ofrece señales suficientes.

La clasificación es determinista y conserva método/confianza. Las reglas cubren
familias comunes y devuelven `other.unclassified` cuando no hay señales fiables;
no se debe adivinar una categoría sólo por similitud. El catálogo se amplía con
casos de prueba revisados para evitar que un ingrediente dentro de un alimento
procesado o para mascotas convierta el producto en un alimento fresco. La API
reclasifica los registros existentes una vez por versión al iniciar, y los
adaptadores guardan la versión vigente en las nuevas ingestas.

El parámetro `supermarket_id` de `/api/products` es opcional: sin él se buscan y
ordenan juntos los productos de todas las tiendas; si se indica, se aplica como
filtro. El parámetro `category` acepta códigos canónicos o alias como “Aves” y
filtra la categoría canónica, nunca el departamento original del proveedor.

### Persistencia y ciclo semanal

- `products`: anuncio actual por supermercado, identificador y nombre originales,
  identidad canónica opcional, precio, cantidad, payload de origen y disponibilidad.
- `canonical_products`: entidad de comparación y categoría universal.
- `price_observations`: histórico inmutable por ejecución; no sobrescribirlo con el
  precio actual.
- `promotions`: campaña, vigencia, precio/referencia si el origen los expone,
  identificador y payload fuente.
- `scrape_log`: resultado, fechas y errores por supermercado; añadir más tarde
  `run_id` a las observaciones para trazabilidad.

El scheduler comprueba cada hora, pero sólo lanza extracción tras 168 horas desde
la última ejecución exitosa. Fallos no avanzan la fecha de éxito. La importación
debe ser idempotente por `(supermarket_id, source_product_id)` y actualizar
`last_seen_at`; los productos ausentes en una extracción completa se marcan
inactivos, nunca se borran junto con su histórico. Las promociones vencidas se
marcan inactivas y se conserva el historial.

## Fuentes verificadas y viabilidad

| Tienda | Fuente/URL pública observada | Datos / recomendación |
|---|---|---|
| Mercadona | [API de categorías](https://tienda.mercadona.es/api/categories/?lang=es) y [tienda online](https://tienda.mercadona.es/) | El endpoint JSON actual devuelve categorías/productos. El propio endpoint no es una API pública documentada; depende de zona/código postal y puede cambiar. Mantener el extractor HTTP actual con límites, cache, reintentos y alertas. No asumir que una respuesta vacía es éxito. |
| Consum | [API catálogo](https://tienda.consum.es/api/rest/V1.0/catalog/product?page=1&limit=1&offset=0&orderById=5&showProducts=true&showRecommendations=false&includeFilters=false) | Endpoint JSON observado: devuelve `totalCount`, EAN, unidades, categorías y `offers`. Es una API usada por la tienda, no documentación/contrato público; revisar paginación y significado de sus importes antes de tratarlos como precio de oferta. La página de [ofertas](https://tienda.consum.es/es/c/ofertas-supermercado/99999) también es visible. |
| Lidl | [Folletos semanales](https://www.lidl.es/c/descubre-nuevas-ofertas-cada-semana-folletos-lidl/s10087402), [web Lidl](https://www.lidl.es/) | Fuente oficial adecuada para promociones y productos anunciados en folleto, con fechas e imágenes. No verifiqué una API oficial documentada para un catálogo completo comparable al de Mercadona/Consum. La web online de Lidl incluye surtido de no alimentación; delimitar a alimentación y ofertas. Extraer páginas/fichas enlazadas del folleto, no depender de una API de terceros. |
| ALDI | [Ofertas semanales](https://www.aldi.es/ofertas.html), [folleto](https://www.aldi.es/folleto.html), [categorías de productos](https://www.aldi.es/productos.html) | La web oficial publica productos/ofertas con precios, precio anterior, cantidad y ventana temporal. ALDI España indica que no dispone de tienda online; esto sirve para comparar productos anunciados, no para asegurar surtido completo, stock o precio en tienda local. La página indica variación por región/tienda. |

Las URLs de Mercadona/Consum son endpoints observados del front-end, no APIs con
SLA. Para producción, confirmar condiciones de uso/robots, no eludir controles de
acceso, limitar ritmo y conservar la atribución/origen. En ALDI/Lidl separar
“precio de folleto” del “precio vigente en tienda” y guardar alcance geográfico y
fechas. Si se necesita cobertura contractual y estable de todas las cadenas,
evaluar un proveedor comercial de datos (por ejemplo [RadarSuper Empresas](https://radarsuper.com/empresas))
frente al coste de mantener scraping; pedir primero cobertura, derechos de uso y
campos de histórico por escrito.

## Fuentes de terceros

Sí, se pueden ingerir terceros y normalizarlos con el mismo `NormalizedProduct`;
la tienda (`supermarket`) y quien proporciona el dato (`data_provider`) deben
permanecer separados. Guardar también `provider_record_url`, `source_payload`,
hora de observación y ubicación/ámbito. Así se puede cotejar un precio contra la
fuente original, detectar datos antiguos y atribuir discrepancias.

| Fuente | Qué aporta y cómo encaja | Riesgo / recomendación |
|---|---|---|
| [RadarSuper Data API](https://radarsuper.com/empresas) | API comercial de precios/promociones/folletos, JSON documentado y prueba anunciada. Integrar mediante un adaptador de proveedor con su API key fuera del repositorio. | Hay una discrepancia pública: la página comercial anuncia 8 cadenas, mientras su [metodología](https://radarsuper.com/metodologia) dice que Lidl y ALDI dejaron de publicar su catálogo con precios en junio de 2026 y que conserva el último precio conocido y folletos. Antes de contratarlo para precios actuales de Lidl/ALDI, pedir un ejemplo reciente de España, cobertura regional y derechos de almacenamiento/reutilización. |
| [Apify Lidl España](https://apify.com/abotapi/lidl-es-scraper/api) y [Apify ALDI](https://apify.com/silver_petalfall/aldi-catalog-price-scraper/input-schema) | Actores de la comunidad que anuncian productos y ofertas estructurados; las páginas publican cobro por resultado (los precios y límites pueden cambiar). Consumir la salida del API del actor y pasarla por nuestros adaptadores, no scrapear a mano su dashboard. | Son servicios de terceros, no de Lidl/ALDI. Validar calidad, coste, licencia de salida, persistencia/caché, continuidad y datos regionales; hacer un lote pequeño antes de depender de ellos. |
| [Open Prices](https://openfoodfacts.github.io/documentation/docs/Open-prices/) / [Open Food Facts](https://openfoodfacts.github.io/openfoodfacts-server/api/) | Datos abiertos/comunitarios de precios observados, tiendas y productos enlazados por código de barras. Útil como evidencia secundaria o para enriquecer GTIN/marca, no como catálogo completo semanal. | Los precios son contribuciones de usuarios y la cobertura puede ser escasa o antigua. Revisar ODbL/condiciones de reutilización y atribución antes de incorporar datos derivados. |
| [Scraper comunitario de Lidl](https://github.com/DavidTorro/SUPERMARKET-API) | Referencia de código que declara usar el endpoint interno `www.lidl.es/q/api/search`; puede ayudar a validar el protocolo y diseñar fixtures. | No es API oficial ni contrato estable. La licencia del código no concede derechos sobre los datos ni elimina condiciones de uso del sitio. No acoplar la API de producción a ese endpoint sin revisión y pruebas. |

No usaría datos de un agregador como “verdad” solo porque devuelve JSON. Política
de precedencia sugerida: precio oficial reciente > proveedor con licencia y fecha
reciente > observación comunitaria fechada > último precio conocido (solo mostrar
como histórico). Mantener cada observación de cada fuente, no sobreescribirla, y
no promediar precios de distintas regiones o tamaños.

## Clasificación: reglas frente a modelos

No usaría Gemini, OpenRouter ni un modelo remoto como clasificador obligatorio del
pipeline semanal: las condiciones y cuotas gratuitas pueden variar, los resultados
pueden cambiar entre ejecuciones y la disponibilidad/uso de datos dependen del plan.
Google documenta límites y precios para la [Gemini API](https://ai.google.dev/gemini-api/docs/pricing)
y los cambios de uso de producto. Eso no es garantía de servicio gratuito ni de
clasificación estable.

Empezar con reglas versionadas + tabla de excepciones manuales + conjunto de casos
golden. Si el catálogo demuestra que faltan reglas, evaluar un modelo local
multilingüe o embeddings sólo para generar candidatos/confianza; persistir el
resultado del modelo y requerir revisión bajo un umbral. El modelo nunca debe
decidir equivalencia de precios sin restricciones explícitas por categoría,
preparación y medida.

## Siguientes pasos de implementación

1. Ejecutar la migración en PostgreSQL y verificar que las columnas aparecen; la API
   de promociones devolverá vacío hasta que cada scraper escriba la tabla.
2. Separar repositorios de lectura/escritura y escribir una transacción de ingestión
   que haga upsert del producto, guarde observación de precio y promociones.
3. Completar parsers oficiales de folletos Lidl y ALDI con fixtures HTML guardados,
   tests de cambios de estructura y fechas de validez; no declararlos como fuente
   de catálogo total.
4. Habilitar resolución de identidad y endpoint de comparación por
   `canonical_product_id`; añadir ranking por categoría y unidad comparable.
5. Añadir métricas de freshness, número de registros rechazados, variación de
   esquema y alertas si una tienda devuelve cero productos.
