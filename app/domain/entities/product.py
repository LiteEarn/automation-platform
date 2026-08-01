"""Product domain entity.

Represents a product that exists independently of promotions.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Product(BaseModel):
    """Domain entity representing a product.

    A product is uniquely identified by its hash (store + product_url).
    It may appear across multiple sources (Promobit, Pelando, Gatry).
    """

    id: int | None = Field(default=None, description="Database primary key")
    external_id: str = Field(default="", description="Identifier from the source website")
    title: str = Field(description="Product title")
    brand: str = Field(default="", description="Product brand")
    category: str = Field(default="", description="Product category")
    store: str = Field(description="Store or retailer name")
    product_url: str = Field(description="URL to the product page")
    image_url: str = Field(default="", description="URL to the product image")
    hash: str = Field(default="", description="Deterministic hash for deduplication")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"from_attributes": True}
