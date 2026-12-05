from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NormalizedProduct(BaseModel):
    """Formato de catálogo independiente del esquema del supermercado."""

    model_config = ConfigDict(str_strip_whitespace=True)

    supermarket: Literal["mercadona", "consum", "lidl", "aldi"]
    data_provider: str = "retailer_public_source"
    source_product_id: str | None = None
    provider_record_url: str | None = None
    gtin: str | None = None
    raw_name: str
    canonical_name: str
    brand: str | None = None
    source_category: str | None = None
    canonical_category: str = "other.unclassified"
    classification_method: Literal["rules", "manual", "model"] = "rules"
    classification_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    price: Decimal = Field(gt=0)
    unit_amount: Decimal | None = Field(default=None, gt=0)
    unit: str | None = None
    canonical_amount: Decimal | None = Field(default=None, gt=0)
    canonical_unit: Literal["g", "ml", "ud"] | None = None
    price_per_unit: Decimal | None = Field(default=None, gt=0)
    url: str | None = None
    image_url: str | None = None
    observed_at: datetime


class Promotion(BaseModel):
    """Promoción asociada al producto, separada del precio de catálogo."""

    source_promotion_id: str | None = None
    data_provider: str = "retailer_public_source"
    provider_record_url: str | None = None
    description: str
    promotion_type: str
    price: Decimal | None = Field(default=None, gt=0)
    previous_price: Decimal | None = Field(default=None, gt=0)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    observed_at: datetime


class CanonicalProduct(BaseModel):
    """Identidad de producto compartida entre anuncios de distintas tiendas."""

    canonical_name: str
    category: str
    brand: str | None = None
    gtin: str | None = None
    attributes: dict[str, str | int | float | bool] = Field(default_factory=dict)
    match_key: str | None = None
