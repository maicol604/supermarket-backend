import asyncio

from app import database


async def main() -> None:
    try:
        await database.connect_db()
        for table in ("supermarkets", "scrape_log", "products"):
            count = await database.fetchval(f"SELECT COUNT(*) FROM {table}")
            print(f"{table}: accessible ({count} rows)")
    finally:
        await database.close_db()


if __name__ == "__main__":
    asyncio.run(main())
