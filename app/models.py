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
    canonical_name: Optional[str] = None
    data_provider: Optional[str] = None
    provider_record_url: Optional[str] = None
    source_product_id: Optional[str] = None
    gtin: Optional[str] = None
    brand: Optional[str] = None
    price: float
    unit_amount: Optional[float] = None
    unit: Optional[str] = None
    canonical_amount: Optional[float] = None
    canonical_unit: Optional[str] = None
    canonical_product_id: Optional[int] = None
    price_per_unit: Optional[float] = None
    category: Optional[str] = None
    canonical_category: Optional[str] = None
    classification_method: Optional[str] = None
    classification_confidence: Optional[float] = None
    url: Optional[str] = None
    image_url: Optional[str] = None
    source_category: Optional[str] = None
    scraped_at: Optional[datetime] = None


class PaginatedProducts(BaseModel):
    data: list[ProductOut]
    total: int
