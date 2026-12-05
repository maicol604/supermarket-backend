"""Script de diagnóstico para verificar la conexión a Supabase."""
import sys
from app.config import settings
from app.database import get_supabase_client


def main():
    print(f"SUPABASE_URL: {settings.supabase_url}")
    print(f"SUPABASE_ANON_KEY: {settings.supabase_anon_key[:20]}...")
    print(f"SUPABASE_SERVICE_ROLE_KEY: {settings.supabase_service_role_key[:20]}...")
    print()

    try:
        client = get_supabase_client()
        print("✅ Cliente inicializado correctamente")
    except Exception as exc:
        print(f"❌ Error inicializando cliente: {exc}")
        sys.exit(1)

    # Probar listar tablas (via información de schema de supabase)
    try:
        # Intentar acceder a una tabla que sabemos que debe existir tras setup_db.sql
        res = client.table("supermarkets").select("*").limit(1).execute()
        print(f"✅ Tabla 'supermarkets' accesible. Filas: {len(res.data)}")
    except Exception as exc:
        print(f"❌ Error accediendo a 'supermarkets': {exc}")
        print("   Posibles causas:")
        print("   - No ejecutaste setup_db.sql")
        print("   - El schema 'public' no está expuesto en la API REST de Supabase")
        print("   - La SUPABASE_URL es incorrecta")

    # Probar scrape_log
    try:
        res = client.table("scrape_log").select("*").limit(1).execute()
        print(f"✅ Tabla 'scrape_log' accesible. Filas: {len(res.data)}")
    except Exception as exc:
        print(f"❌ Error accediendo a 'scrape_log': {exc}")

    # Probar products
    try:
        res = client.table("products").select("*").limit(1).execute()
        print(f"✅ Tabla 'products' accesible. Filas: {len(res.data)}")
    except Exception as exc:
        print(f"❌ Error accediendo a 'products': {exc}")


if __name__ == "__main__":
    main()
