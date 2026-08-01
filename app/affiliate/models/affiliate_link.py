"""AffiliateLink domain entity.

Represents a generated affiliate link for a product.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class LinkStatus(str, Enum):
    """Status of an affiliate link."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    EXPIRED = "expired"
    BROKEN = "broken"


class AffiliateLink(BaseModel):
    """Domain entity representing an affiliate link.

    A product may have multiple affiliate links (one per provider, per campaign).
    """

    id: int | None = Field(default=None, description="Database primary key")
    product_id: int = Field(description="Foreign key to the associated Product")
    provider: str = Field(description="Provider identifier")
    original_url: str = Field(description="Original product URL")
    affiliate_url: str = Field(description="Generated affiliate URL")
    campaign: str = Field(default="", description="Campaign identifier (e.g. instagram, black_friday)")
    sub_id: str = Field(default="", description="Sub-tracking identifier")
    short_url: str = Field(default="", description="Shortened affiliate URL if available")
    metadata: dict = Field(default_factory=dict, description="Provider-specific metadata")
    status: LinkStatus = Field(default=LinkStatus.ACTIVE, description="Link status")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"from_attributes": True}
