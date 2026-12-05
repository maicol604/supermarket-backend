from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app import database
from app.catalog.maintenance import reclassify_existing_products
from app.routers import products, promotions, supermarkets, scraping


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await database.connect_db()
    try:
        await reclassify_existing_products()
        yield
    finally:
        await database.close_db()


app = FastAPI(
    title="Comparador Precios Super API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products.router, prefix="/api")
app.include_router(promotions.router, prefix="/api")
app.include_router(supermarkets.router, prefix="/api")
app.include_router(scraping.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
