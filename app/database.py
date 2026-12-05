import asyncpg
from asyncpg import Pool

from app.config import settings
from app.logger import get_logger

logger = get_logger(__name__)
_pool: Pool | None = None


async def connect_db() -> None:
    global _pool
    if _pool is not None:
        return
    try:
        _pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=1,
            max_size=10,
        )
    except (OSError, TimeoutError, asyncpg.PostgresError) as exc:
        logger.error("Could not connect to PostgreSQL: %s", exc)
        raise ConnectionError("Could not connect to PostgreSQL.") from exc


async def close_db() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> Pool:
    if _pool is None:
        raise RuntimeError("PostgreSQL pool is not initialized.")
    return _pool


async def fetch(query: str, *args):
    try:
        return await get_pool().fetch(query, *args)
    except (asyncpg.PostgresConnectionError, OSError, TimeoutError) as exc:
        logger.error("PostgreSQL query could not connect: %s", exc)
        raise ConnectionError("Could not connect to PostgreSQL.") from exc


async def fetchrow(query: str, *args):
    try:
        return await get_pool().fetchrow(query, *args)
    except (asyncpg.PostgresConnectionError, OSError, TimeoutError) as exc:
        logger.error("PostgreSQL query could not connect: %s", exc)
        raise ConnectionError("Could not connect to PostgreSQL.") from exc


async def fetchval(query: str, *args):
    try:
        return await get_pool().fetchval(query, *args)
    except (asyncpg.PostgresConnectionError, OSError, TimeoutError) as exc:
        logger.error("PostgreSQL query could not connect: %s", exc)
        raise ConnectionError("Could not connect to PostgreSQL.") from exc


async def execute(query: str, *args):
    try:
        return await get_pool().execute(query, *args)
    except (asyncpg.PostgresConnectionError, OSError, TimeoutError) as exc:
        logger.error("PostgreSQL query could not connect: %s", exc)
        raise ConnectionError("Could not connect to PostgreSQL.") from exc
