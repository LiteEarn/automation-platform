"""PublicationEvent domain entity.

An immutable audit record of one publication lifecycle transition for a
Telegram post (created/queued, sending, sent, failed). The sequence of
events for a post is its publication history (Story-008).
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.telegram.models.promotion_post import PostStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PublicationEvent(BaseModel):
    """Domain entity representing a single publication history event."""

    id: int | None = Field(default=None, description="Database primary key")
    post_id: int = Field(description="Foreign key to the Telegram post")
    promotion_id: int = Field(description="Foreign key to the associated Promotion")
    status: PostStatus = Field(description="The post status this event records")
    detail: str = Field(default="", description="Contextual detail (e.g. last error, target chat)")
    created_at: datetime = Field(default_factory=_utcnow, description="When the transition happened")

    model_config = {"from_attributes": True}
