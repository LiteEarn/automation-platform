"""TelegramPublisherService — send promotion posts and track their status.

The service receives its dependencies (bot contract, post repository,
formatter, config values) through the constructor and is the only place
that translates a promotion into a Telegram message and persists the
resulting status.
"""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.providers.base import TelegramBot
from app.telegram.repositories.base import PostRepository
from app.telegram.services.message_formatter import PromotionMessageFormatter
from app.telegram.services.publication_history import PublicationHistoryService
from app.telegram.services.publication_rules import PublicationRulesService


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TelegramPublisherService:
    """Publish promotion posts to Telegram and track their lifecycle."""

    def __init__(
        self,
        bot: TelegramBot,
        post_repo: PostRepository,
        chat_id: str = "",
        parse_mode: str = "HTML",
        formatter: PromotionMessageFormatter | None = None,
        history: PublicationHistoryService | None = None,
        rules: PublicationRulesService | None = None,
    ) -> None:
        self._bot = bot
        self._post_repo = post_repo
        self._chat_id = chat_id
        self._parse_mode = parse_mode
        self._formatter = formatter or PromotionMessageFormatter()
        self._history = history
        self._rules = rules

    @property
    def bot(self) -> TelegramBot:
        """Return the configured bot contract."""
        return self._bot

    def publish(
        self,
        promotion: Promotion,
        product: Product | None = None,
        chat_id: str = "",
        scheduled_at: datetime | None = None,
        affiliate_url: str = "",
        quality_score: float | None = None,
    ) -> PromotionPost:
        """Create a post for a promotion and send or queue it.

        Args:
            promotion: The promotion to publish.
            product: Optional product used to enrich the message.
            chat_id: Target chat; falls back to the configured default.
            scheduled_at: When the post becomes due. A future value queues the
                post; ``None`` or a past value sends it immediately.
            affiliate_url: Optional monetized affiliate URL to embed in the post.
            quality_score: Latest product quality score, used by the publication
                rules when they require a minimum.

        Returns:
            The persisted post with its final status.
        """
        self._ensure_approved(promotion, product=product, quality_score=quality_score)
        if scheduled_at is not None and scheduled_at > _utcnow():
            return self.queue_post(
                promotion,
                product=product,
                chat_id=chat_id,
                scheduled_at=scheduled_at,
                affiliate_url=affiliate_url,
                quality_score=quality_score,
            )
        return self.send_post(
            self._build_post(promotion, product, chat_id, affiliate_url)
        )

    def queue_post(
        self,
        promotion: Promotion,
        product: Product | None = None,
        chat_id: str = "",
        scheduled_at: datetime | None = None,
        affiliate_url: str = "",
        quality_score: float | None = None,
    ) -> PromotionPost:
        """Create and persist a queued post without sending it.

        Args:
            promotion: The promotion to queue.
            product: Optional product used to enrich the message.
            chat_id: Target chat; falls back to the configured default.
            scheduled_at: When the post becomes due; ``None`` means immediately
                due (dispatched on the next ``send_due``).
            affiliate_url: Optional monetized affiliate URL to embed in the post.
            quality_score: Latest product quality score, used by the publication
                rules when they require a minimum.

        Returns:
            The persisted post in the ``queued`` state.
        """
        self._ensure_approved(promotion, product=product, quality_score=quality_score)
        post = self._build_post(promotion, product, chat_id, affiliate_url)
        post.scheduled_at = scheduled_at
        post.status = PostStatus.QUEUED
        saved = self._post_repo.save(post)
        self._record(saved, PostStatus.QUEUED)
        logger.info(
            "Queued Telegram post for promotion {} (id={}) to chat {} at {}",
            promotion.id, saved.id, saved.chat_id, scheduled_at or "when due",
        )
        return saved

    def _build_post(
        self,
        promotion: Promotion,
        product: Product | None,
        chat_id: str,
        affiliate_url: str = "",
    ) -> PromotionPost:
        """Create an unsaved post entity for a promotion."""
        if promotion.id is None:
            raise ValueError("Cannot publish a promotion without a persisted id")
        text = self._formatter.format(promotion, product, affiliate_url=affiliate_url)
        target_chat = chat_id or self._chat_id
        return PromotionPost(
            promotion_id=promotion.id,
            chat_id=target_chat,
            text=text,
            affiliate_url=affiliate_url,
        )

    def send_post(self, post: PromotionPost) -> PromotionPost:
        """Send a post immediately, updating its tracked status.

        Args:
            post: The post to send (may not be persisted yet).

        Returns:
            The post with its final status (``sent`` or ``failed``).
        """
        post.status = PostStatus.SENDING
        post.attempts += 1
        post.error = ""
        post = self._post_repo.save(post) if post.id is None else self._post_repo.update(post)
        self._record(post, PostStatus.SENDING)

        try:
            message_id = self._bot.send_message(
                post.chat_id,
                post.text,
                parse_mode=self._parse_mode,
            )
        except Exception as exc:  # noqa: BLE001 - failures are tracked, not raised
            post.status = PostStatus.FAILED
            post.error = str(exc)
            post = self._post_repo.update(post)
            self._record(post, PostStatus.FAILED, detail=post.error)
            logger.error(
                "Telegram send failed for post {} to chat {}: {}",
                post.id, post.chat_id, exc,
            )
            return post

        post.status = PostStatus.SENT
        post.sent_at = _utcnow()
        post.telegram_message_id = message_id
        post = self._post_repo.update(post)
        self._record(post, PostStatus.SENT)
        logger.info(
            "Telegram post {} sent to chat {} (message {})",
            post.id, post.chat_id, message_id,
        )
        return post

    def _record(self, post: PromotionPost, status: PostStatus, detail: str = "") -> None:
        """Record a publication history event when a recorder is configured."""
        if self._history is not None and post.id is not None:
            self._history.record(post, status, detail=detail)

    def _ensure_approved(
        self, promotion: Promotion, product: Product | None, quality_score: float | None
    ) -> None:
        """Gate publication through the rules service, raising on rejection."""
        if self._rules is not None:
            self._rules.approve(promotion, product=product, quality_score=quality_score)

    def send_due(self, now: datetime | None = None) -> list[PromotionPost]:
        """Send every queued post that is due at or before *now*.

        Args:
            now: Reference timestamp; defaults to the current UTC time.

        Returns:
            The list of posts that were dispatched.
        """
        due = self._post_repo.find_queued_due(now or _utcnow())
        dispatched: list[PromotionPost] = []
        for post in due:
            dispatched.append(self.send_post(post))
        return dispatched

    def status_summary(self) -> dict[str, int]:
        """Return the tracked status counts from the repository."""
        return self._post_repo.count_by_status()
