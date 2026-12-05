from abc import ABC, abstractmethod
from app.utils.normalization import normalize_name, parse_unit, parse_price


class BaseScraper(ABC):
    @abstractmethod
    async def scrape(self) -> int:
        """Ejecuta el scraping y devuelve el número de productos guardados."""
        pass

    def normalize_name(self, raw_name: str) -> str:
        return normalize_name(raw_name)

    def parse_unit(self, raw_unit: str) -> tuple[float | None, str | None]:
        return parse_unit(raw_unit)

    def parse_price(self, raw_price: str) -> float | None:
        return parse_price(raw_price)
