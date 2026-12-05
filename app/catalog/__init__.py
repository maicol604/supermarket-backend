"""Modelos y reglas deterministas del catálogo unificado."""

from app.catalog.classification import classify_product
from app.catalog.models import CanonicalProduct, NormalizedProduct, Promotion

__all__ = ["CanonicalProduct", "NormalizedProduct", "Promotion", "classify_product"]
