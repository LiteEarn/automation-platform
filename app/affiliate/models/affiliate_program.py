"""AffiliateProgram domain entity.

Represents a configured affiliate program with credentials.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class ProgramStatus(str, Enum):
    """Status of an affiliate program."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING = "pending"
    SUSPENDED = "suspended"


class AffiliateProgram(BaseModel):
    """Domain entity representing an affiliate program.

    Stores credentials and configuration for a specific affiliate provider.
    """

    id: int | None = Field(default=None, description="Database primary key")
    provider: str = Field(description="Provider identifier (amazon, shopee, etc.)")
    name: str = Field(description="Human-readable program name")
    enabled: bool = Field(default=True, description="Whether this program is active")
    api_key: str = Field(default="", description="API key for the provider")
    api_secret: str = Field(default="", description="API secret for the provider")
    access_token: str = Field(default="", description="Access token for OAuth providers")
    refresh_token: str = Field(default="", description="Refresh token for OAuth providers")
    configuration: dict = Field(default_factory=dict, description="Additional provider-specific config")
    status: ProgramStatus = Field(default=ProgramStatus.ACTIVE, description="Program status")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"from_attributes": True}
