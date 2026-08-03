"""AffiliateCommission domain entity.

Represents an affiliate commission earned from a product conversion, tied to
the affiliate link (and optionally the promotion / Telegram post) that drove it.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class CommissionStatus(str, Enum):
    """Lifecycle status of an affiliate commission."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    PAID = "paid"
    VOIDED = "voided"


class AffiliateCommission(BaseModel):
    """Domain entity representing an affiliate commission.

    ``reference`` is the provider transaction id and is used to keep
    recording idempotent (a reference may be recorded at most once).
    """

    id: int | None = Field(default=None, description="Database primary key")
    affiliate_link_id: int | None = Field(
        default=None, description="Foreign key to the affiliate link that earned it"
    )
    product_id: int = Field(description="Foreign key to the associated Product")
    provider: str = Field(description="Provider identifier (amazon, shopee, etc.)")
    promotion_id: int | None = Field(default=None, description="Foreign key to the Promotion")
    post_id: int | None = Field(default=None, description="Foreign key to the Telegram post")
    amount: float = Field(ge=0.0, description="Commission amount")
    currency: str = Field(default="BRL", description="Commission currency code")
    status: CommissionStatus = Field(default=CommissionStatus.PENDING, description="Commission status")
    reference: str = Field(default="", description="Provider transaction reference (dedupe key)")
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"from_attributes": True}
