import asyncio
import httpx
from supabase import create_client, Client
from app.config import settings
from app.logger import get_logger

logger = get_logger(__name__)


def get_supabase_client() -> Client:
    try:
        logger.info(f"Initializing Supabase client with URL: {settings.supabase_url}")
        return create_client(settings.supabase_url, settings.supabase_service_role_key)
    except Exception as exc:
        logger.error(f"Failed to initialize Supabase client: {exc}")
        raise


supabase: Client = get_supabase_client()


async def supabase_execute(query_builder):
    """Ejecuta un query builder de supabase-py en un thread para no bloquear el event loop."""
    loop = asyncio.get_event_loop()
    try:
        return await loop.run_in_executor(None, lambda: query_builder.execute())
    except httpx.ConnectError as exc:
        logger.error(f"Cannot connect to Supabase ({settings.supabase_url}): {exc}")
        raise ConnectionError(
            f"Cannot connect to database at {settings.supabase_url}. "
            "Check that the URL is correct and that the container/host has internet access."
        ) from exc
    except Exception as exc:
        # PostgREST errors suelen venir como dict con 'message' y 'code'
        error_msg = str(exc)
        if hasattr(exc, "json"):
            try:
                error_body = exc.json()
                if isinstance(error_body, dict):
                    code = error_body.get("code", "unknown")
                    msg = error_body.get("message", error_msg)
                    hint = error_body.get("hint")
                    error_msg = f"[{code}] {msg}"
                    if hint:
                        error_msg += f" (hint: {hint})"
            except Exception:
                pass
        logger.error(f"Database query failed: {error_msg}")
        raise RuntimeError(f"Database error: {error_msg}") from exc
