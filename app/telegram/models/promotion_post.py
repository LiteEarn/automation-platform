"""PromotionPost domain entity.

Represents a single Telegram post created from a promotion, tracking its
lifecycle through the ``PostStatus`` states.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class PostStatus(str, Enum):
    """Possible states of a Telegram post."""

    QUEUED = "queued"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PromotionPost(BaseModel):
    """Domain entity representing a Telegram post for a promotion.

    A post is created from a promotion (and its product, when available)
    and tracks whether it is queued, being sent, already sent or failed.
    """

    id: int | None = Field(default=None, description="Database primary key")
    promotion_id: int = Field(description="Foreign key to the associated Promotion")
    chat_id: str = Field(description="Telegram chat/channel id the post goes to")
    text: str = Field(description="Rendered message text")
    status: PostStatus = Field(default=PostStatus.QUEUED, description="Post lifecycle status")
    scheduled_at: datetime | None = Field(
        default=None, description="When the post becomes due; None means due immediately"
    )
    sent_at: datetime | None = Field(default=None, description="When the post was sent")
    telegram_message_id: str = Field(
        default="", description="Message id returned by the Telegram API"
    )
    error: str = Field(default="", description="Last send error message")
    attempts: int = Field(default=0, description="Number of send attempts")
    affiliate_url: str = Field(
        default="", description="Monetized affiliate URL embedded in the post, when available"
    )
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    model_config = {"from_attributes": True}
