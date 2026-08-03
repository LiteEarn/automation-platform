"""Tests for PromoScheduler."""

from datetime import datetime, timedelta, timezone

from app.domain.entities.promotion import Promotion
from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.providers.fake import FakeTelegramBot
from app.telegram.repositories.base import PostRepository
from app.telegram.services.publisher import TelegramPublisherService
from app.telegram.services.scheduler import PromoScheduler


class _InMemoryPostRepo(PostRepository):
    """Minimal in-memory PostRepository for scheduler tests."""

    def __init__(self) -> None:
        self._posts: dict[int, PromotionPost] = {}
        self._next_id = 1

    def save(self, post: PromotionPost) -> PromotionPost:
        post.id = self._next_id
        self._next_id += 1
        self._posts[post.id] = post
        return post

    def update(self, post: PromotionPost) -> PromotionPost:
        self._posts[post.id] = post
        return post

    def find_by_id(self, post_id: int) -> PromotionPost | None:
        return self._posts.get(post_id)

    def find_by_promotion(self, promotion_id: int) -> list[PromotionPost]:
        return [p for p in self._posts.values() if p.promotion_id == promotion_id]

    def find_queued(self) -> list[PromotionPost]:
        return [p for p in self._posts.values() if p.status == PostStatus.QUEUED]

    def find_queued_due(self, now: datetime) -> list[PromotionPost]:
        return [
            p
            for p in self._posts.values()
            if p.status == PostStatus.QUEUED
            and (p.scheduled_at is None or p.scheduled_at <= now)
        ]

    def find_all(self) -> list[PromotionPost]:
        return list(self._posts.values())

    def count(self) -> int:
        return len(self._posts)

    def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for p in self._posts.values():
            counts[p.status.value] = counts.get(p.status.value, 0) + 1
        return counts


def _make_promotion(**overrides) -> Promotion:
    defaults = {
        "id": 7,
        "product_id": 3,
        "source": "promobit",
        "promotion_url": "https://promobit.com/ofertas/7",
        "current_price": 99.9,
    }
    defaults.update(overrides)
    return Promotion(**defaults)


def _future(days: int = 1) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days)


class TestPromoScheduler:
    def test_queue_creates_queued_post(self) -> None:
        repo = _InMemoryPostRepo()
        scheduler = PromoScheduler(
            TelegramPublisherService(FakeTelegramBot(), repo, chat_id="@c")
        )

        post = scheduler.queue(_make_promotion(), scheduled_at=_future())

        assert post.status == PostStatus.QUEUED
        assert post.scheduled_at is not None
        assert repo.count() == 1

    def test_queue_without_time_is_immediately_due(self) -> None:
        repo = _InMemoryPostRepo()
        scheduler = PromoScheduler(
            TelegramPublisherService(FakeTelegramBot(), repo, chat_id="@c")
        )

        post = scheduler.queue(_make_promotion())

        assert post.status == PostStatus.QUEUED
        assert post.scheduled_at is None

    def test_dispatch_due_sends_due_posts(self) -> None:
        bot = FakeTelegramBot()
        repo = _InMemoryPostRepo()
        scheduler = PromoScheduler(TelegramPublisherService(bot, repo, chat_id="@c"))

        scheduler.queue(_make_promotion(id=1), scheduled_at=_future(days=-1))
        scheduler.queue(_make_promotion(id=2), scheduled_at=_future())

        dispatched = scheduler.dispatch_due()

        assert len(dispatched) == 1
        assert dispatched[0].status == PostStatus.SENT
        assert len(bot.sent_messages) == 1

    def test_dispatch_due_empty(self) -> None:
        repo = _InMemoryPostRepo()
        scheduler = PromoScheduler(
            TelegramPublisherService(FakeTelegramBot(), repo, chat_id="@c")
        )
        assert scheduler.dispatch_due() == []

    def test_queue_passes_affiliate_url_through(self) -> None:
        repo = _InMemoryPostRepo()
        scheduler = PromoScheduler(
            TelegramPublisherService(FakeTelegramBot(), repo, chat_id="@c")
        )

        post = scheduler.queue(
            _make_promotion(),
            scheduled_at=_future(),
            affiliate_url="https://aff.example/buy",
        )

        assert post.status == PostStatus.QUEUED
        assert post.affiliate_url == "https://aff.example/buy"
        assert '<a href="https://aff.example/buy">Comprar</a>' in post.text
