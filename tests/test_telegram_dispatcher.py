"""Tests for PromoDispatcher — the automated dispatch loop."""

from datetime import datetime, timedelta, timezone
from typing import Callable

import pytest

from app.domain.entities.promotion import Promotion
from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.providers.fake import FakeTelegramBot
from app.telegram.repositories.base import PostRepository
from app.telegram.services.dispatcher import PromoDispatcher
from app.telegram.services.publisher import TelegramPublisherService
from app.telegram.services.scheduler import PromoScheduler


class _InMemoryPostRepo(PostRepository):
    """Minimal in-memory PostRepository for dispatcher tests."""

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
            if p.status == PostStatus.QUEUED and (p.scheduled_at is None or p.scheduled_at <= now)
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


class _StubScheduler:
    """Duck-typed scheduler exposing only ``dispatch_due``."""

    def __init__(self, dispatch_due: Callable[[], list[PromotionPost]]) -> None:
        self._dispatch = dispatch_due

    def dispatch_due(self) -> list[PromotionPost]:
        return self._dispatch()


class _RecordingSleeper:
    """Records every sleep call instead of sleeping."""

    def __init__(self) -> None:
        self.calls: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def _past(days: int = 1) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _make_promotion(pid: int) -> Promotion:
    return Promotion(
        id=pid,
        product_id=3,
        source="promobit",
        promotion_url=f"https://promobit.com/ofertas/{pid}",
        current_price=99.9,
    )


class TestPromoDispatcher:
    def test_run_dispatches_each_tick_and_sleeps_between(self) -> None:
        bot = FakeTelegramBot()
        repo = _InMemoryPostRepo()
        scheduler = PromoScheduler(TelegramPublisherService(bot, repo, chat_id="@c"))
        sleeper = _RecordingSleeper()
        dispatcher = PromoDispatcher(scheduler, interval_seconds=2.5, sleep_fn=sleeper)

        scheduler.queue(_make_promotion(1), scheduled_at=_past())
        scheduler.queue(_make_promotion(2), scheduled_at=_past())

        ticks = dispatcher.run(max_iterations=3)

        assert ticks == 3
        assert sleeper.calls == [2.5, 2.5]
        assert len(bot.sent_messages) == 2

    def test_run_zero_iterations_returns_zero(self) -> None:
        dispatcher = PromoDispatcher(_StubScheduler(lambda: []), sleep_fn=_RecordingSleeper())

        assert dispatcher.run(max_iterations=0) == 0

    def test_run_continues_after_tick_failure(self) -> None:
        calls = {"n": 0}

        def flaky_dispatch() -> list[PromotionPost]:
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("boom")
            return []

        sleeper = _RecordingSleeper()
        dispatcher = PromoDispatcher(_StubScheduler(flaky_dispatch), sleep_fn=sleeper)

        ticks = dispatcher.run(max_iterations=2)

        assert ticks == 2
        assert calls["n"] == 2
        assert len(sleeper.calls) == 1

    def test_run_forever_until_interrupt(self) -> None:
        calls = {"n": 0}

        def dispatch() -> list[PromotionPost]:
            calls["n"] += 1
            return []

        def sleeper(seconds: float) -> None:
            raise KeyboardInterrupt

        dispatcher = PromoDispatcher(_StubScheduler(dispatch), sleep_fn=sleeper)

        with pytest.raises(KeyboardInterrupt):
            dispatcher.run(max_iterations=None)

        assert calls["n"] == 1

    def test_interval_seconds_property(self) -> None:
        dispatcher = PromoDispatcher(_StubScheduler(lambda: []), interval_seconds=12.5)

        assert dispatcher.interval_seconds == 12.5

    def test_negative_interval_rejected(self) -> None:
        with pytest.raises(ValueError):
            PromoDispatcher(_StubScheduler(lambda: []), interval_seconds=-1)
