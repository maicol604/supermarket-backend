from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import products, supermarkets, scraping
from bot.telegram_bot import start_bot, stop_bot
from app.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Arranca el bot de Telegram junto con la API y lo detiene al cerrar."""
    await start_bot()
    yield
    await stop_bot()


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
app.include_router(supermarkets.router, prefix="/api")
app.include_router(scraping.router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
