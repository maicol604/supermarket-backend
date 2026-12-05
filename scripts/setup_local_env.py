import secrets
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"


def main() -> None:
    if ENV_PATH.exists():
        raise SystemExit(f"{ENV_PATH} already exists; refusing to overwrite credentials.")

    database_name = "supermarket"
    database_user = "supermarket"
    database_password = secrets.token_hex(24)
    database_port = "5433"
    values = {
        "POSTGRES_DB": database_name,
        "POSTGRES_USER": database_user,
        "POSTGRES_PASSWORD": database_password,
        "POSTGRES_PORT": database_port,
        "DATABASE_URL": (
            f"postgresql://{database_user}:{database_password}"
            f"@127.0.0.1:{database_port}/{database_name}"
        ),
        "SCRAPE_INTERVAL_HOURS": "168",
    }
    ENV_PATH.write_text(
        "# Local-only credentials generated for Docker Compose.\n"
        + "".join(f"{key}={value}\n" for key, value in values.items()),
        encoding="utf-8",
    )
    ENV_PATH.chmod(0o600)
    print("Created .env with local-only random credentials.")
    print("Start the stack with: python scripts/start_local.py")


if __name__ == "__main__":
    main()
