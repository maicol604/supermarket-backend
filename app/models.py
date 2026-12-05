from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supermarket_id: int
    supermarket_name: Optional[str] = None
    name: str
    raw_name: Optional[str] = None
    price: float
    unit_amount: Optional[float] = None
    unit: Optional[str] = None
    price_per_unit: Optional[float] = None
    category: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None
    scraped_at: Optional[datetime] = None


class PaginatedProducts(BaseModel):
    data: list[ProductOut]
    total: int
