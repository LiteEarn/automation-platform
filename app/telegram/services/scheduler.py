"""PromoScheduler — queue and dispatch scheduled Telegram posts.

``queue`` enqueues a promotion post for a future time and ``dispatch_due``
sends whatever is due. The automated, background trigger of this queue is
provided by :class:`app.telegram.services.dispatcher.PromoDispatcher`
(Story-005).
"""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.telegram.models.promotion_post import PromotionPost
from app.telegram.services.publisher import TelegramPublisherService


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PromoScheduler:
    """Schedule promotion posts and dispatch due ones."""

    def __init__(self, publisher: TelegramPublisherService) -> None:
        self._publisher = publisher

    def queue(
        self,
        promotion: Promotion,
        product: Product | None = None,
        chat_id: str = "",
        scheduled_at: datetime | None = None,
        affiliate_url: str = "",
        quality_score: float | None = None,
    ) -> PromotionPost:
        """Queue a promotion post to be sent at *scheduled_at*.

        Args:
            promotion: The promotion to schedule.
            product: Optional product used to enrich the message.
            chat_id: Target chat; falls back to the configured default.
            scheduled_at: When the post becomes due. ``None`` queues it as
                immediately due (dispatched on the next ``dispatch_due``).
            affiliate_url: Optional monetized affiliate URL to embed in the post.
            quality_score: Latest product quality score, used by the publication
                rules when they require a minimum.

        Returns:
            The persisted queued post.
        """
        post = self._publisher.queue_post(
            promotion,
            product=product,
            chat_id=chat_id,
            scheduled_at=scheduled_at,
            affiliate_url=affiliate_url,
            quality_score=quality_score,
        )
        logger.debug(
            "Scheduled post id={} for promotion {} at {}",
            post.id, promotion.id, scheduled_at or "immediately",
        )
        return post

    def dispatch_due(self, now: datetime | None = None) -> list[PromotionPost]:
        """Send every queued post that is due at or before *now*.

        Args:
            now: Reference timestamp; defaults to the current UTC time.

        Returns:
            The list of dispatched posts.
        """
        dispatched = self._publisher.send_due(now or _utcnow())
        logger.info("Dispatched {} due Telegram post(s)", len(dispatched))
        return dispatched
