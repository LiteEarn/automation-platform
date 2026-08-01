"""Promotion domain entity.

Represents a promotional offer tied to a specific product.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class PromotionStatus(str, Enum):
    """Possible states of a promotion."""

    ACTIVE = "active"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


class Promotion(BaseModel):
    """Domain entity representing a promotion.

    A promotion always belongs to exactly one Product.
    The same product may accumulate promotions over time from different sources.
    """

    id: int | None = Field(default=None, description="Database primary key")
    product_id: int = Field(description="Foreign key to the associated Product")
    source: str = Field(description="Source website name (e.g. promobit, pelando, gatry)")
    promotion_url: str = Field(description="URL to the promotion page")
    current_price: float | None = Field(default=None, description="Current promotional price")
    original_price: float | None = Field(default=None, description="Original price before discount")
    discount_percentage: float | None = Field(default=None, description="Discount percentage if available")
    currency: str = Field(default="BRL", description="Currency code")
    posted_at: datetime | None = Field(default=None)
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: PromotionStatus = Field(default=PromotionStatus.UNKNOWN)
    hash: str = Field(default="", description="Deterministic hash for deduplication")

    model_config = {"from_attributes": True}
