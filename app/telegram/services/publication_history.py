"""PublicationHistoryService — record and query publication history events.

Every lifecycle transition of a Telegram post (queued, sending, sent, failed)
is recorded as an immutable ``PublicationEvent``, giving operators an audit
trail of every publication (Story-008).
"""

from __future__ import annotations

from loguru import logger

from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.models.publication_event import PublicationEvent
from app.telegram.repositories.base import PublicationEventRepository


class PublicationHistoryService:
    """Record and query the publication history event log."""

    def __init__(self, event_repo: PublicationEventRepository) -> None:
        self._repo = event_repo

    def record(
        self,
        post: PromotionPost,
        status: PostStatus,
        detail: str = "",
    ) -> PublicationEvent:
        """Record a lifecycle event for a persisted post.

        Args:
            post: The post that transitioned (must have an id).
            status: The status the post transitioned to.
            detail: Optional contextual detail (e.g. the last error message).

        Returns:
            The persisted event.
        """
        if post.id is None:
            raise ValueError("Cannot record history for an unsaved post")
        event = PublicationEvent(
            post_id=post.id,
            promotion_id=post.promotion_id,
            status=status,
            detail=detail,
        )
        saved = self._repo.save(event)
        logger.debug(
            "Recorded publication event post={} promotion={} status={}",
            saved.post_id, saved.promotion_id, saved.status.value,
        )
        return saved

    def history_for_post(self, post_id: int) -> list[PublicationEvent]:
        """Return the chronological publication history for a post."""
        return self._repo.find_by_post(post_id)

    def history_for_promotion(self, promotion_id: int) -> list[PublicationEvent]:
        """Return the chronological publication history for a promotion."""
        return self._repo.find_by_promotion(promotion_id)

    def recent(self, limit: int = 20) -> list[PublicationEvent]:
        """Return the most recent events, newest first."""
        return self._repo.find_all(limit=limit)

    def count(self) -> int:
        """Total number of recorded publication events."""
        return self._repo.count()

    def count_by_status(self) -> dict[str, int]:
        """Publication events grouped by status."""
        return self._repo.count_by_status()
