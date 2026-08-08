"""Tests for TelegramPublisherService."""

from datetime import datetime, timedelta, timezone

import pytest

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.models.publication_event import PublicationEvent
from app.telegram.providers.fake import FakeTelegramBot
from app.telegram.repositories.base import PostRepository, PublicationEventRepository
from app.telegram.services.publication_history import PublicationHistoryService
from app.telegram.services.publication_rules import (
    PublicationRejectedError,
    PublicationRulesService,
)
from app.telegram.services.publisher import TelegramPublisherService


class _InMemoryEventRepo(PublicationEventRepository):
    """In-memory PublicationEventRepository for history recording tests."""

    def __init__(self) -> None:
        self.events: list[PublicationEvent] = []
        self._next_id = 1

    def save(self, event: PublicationEvent) -> PublicationEvent:
        saved = event.model_copy(update={"id": self._next_id})
        self._next_id += 1
        self.events.append(saved)
        return saved

    def find_by_post(self, post_id: int) -> list[PublicationEvent]:
        return [e for e in self.events if e.post_id == post_id]

    def find_by_promotion(self, promotion_id: int) -> list[PublicationEvent]:
        return [e for e in self.events if e.promotion_id == promotion_id]

    def find_all(self, limit: int | None = None) -> list[PublicationEvent]:
        rows = sorted(self.events, key=lambda e: e.id, reverse=True)
        return rows[:limit] if limit is not None else rows

    def count(self) -> int:
        return len(self.events)

    def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for e in self.events:
            counts[e.status.value] = counts.get(e.status.value, 0) + 1
        return counts


class _InMemoryPostRepo(PostRepository):
    """In-memory PostRepository for deterministic service tests."""

    def __init__(self) -> None:
        self._posts: dict[int, PromotionPost] = {}
        self._next_id = 1

    def save(self, post: PromotionPost) -> PromotionPost:
        post.id = self._next_id
        self._next_id += 1
        self._posts[post.id] = post
        return post

    def update(self, post: PromotionPost) -> PromotionPost:
        if post.id is None:
            raise ValueError("Cannot update post without an id")
        self._posts[post.id] = post
        return post

    def find_by_id(self, post_id: int) -> PromotionPost | None:
        return self._posts.get(post_id)

    def find_by_promotion(self, promotion_id: int) -> list[PromotionPost]:
        return [p for p in self._posts.values() if p.promotion_id == promotion_id]

    def find_queued(self) -> list[PromotionPost]:
        return [p for p in self._posts.values() if p.status == PostStatus.QUEUED]

    def find_queued_due(self, now: datetime) -> list[PromotionPost]:
        due = []
        for p in self._posts.values():
            if p.status != PostStatus.QUEUED:
                continue
            if p.scheduled_at is None or p.scheduled_at <= now:
                due.append(p)
        return sorted(due, key=lambda p: p.created_at)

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
        "original_price": 199.0,
        "discount_percentage": 50.0,
        "currency": "BRL",
    }
    defaults.update(overrides)
    return Promotion(**defaults)


def _make_product(**overrides) -> Product:
    defaults = {
        "id": 3,
        "title": "Smartphone Pro",
        "store": "Amazon",
        "product_url": "https://amazon.com.br/dp/B0TEST",
    }
    defaults.update(overrides)
    return Product(**defaults)


def _make_service(bot=None, chat_id="@default", **kw) -> tuple[TelegramPublisherService, _InMemoryPostRepo]:
    repo = _InMemoryPostRepo()
    service = TelegramPublisherService(
        bot or FakeTelegramBot(),
        repo,
        chat_id=chat_id,
        **kw,
    )
    return service, repo


def _future(days: int = 1) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days)


class TestPublish:
    def test_rejects_unsaved_promotion(self) -> None:
        service, _ = _make_service()
        with pytest.raises(ValueError, match="persisted id"):
            service.publish(_make_promotion(id=None))

    def test_sends_immediately(self) -> None:
        bot = FakeTelegramBot()
        service, repo = _make_service(bot=bot)

        post = service.publish(_make_promotion(), _make_product())

        assert post.status == PostStatus.SENT
        assert post.sent_at is not None
        assert post.telegram_message_id == "msg-1"
        assert post.attempts == 1
        assert repo.count() == 1
        assert len(bot.sent_messages) == 1
        assert bot.sent_messages[0]["chat_id"] == "@default"
        assert "Smartphone Pro" in bot.sent_messages[0]["text"]

    def test_uses_configured_default_chat(self) -> None:
        bot = FakeTelegramBot()
        service, _ = _make_service(bot=bot, chat_id="@my_channel")

        service.publish(_make_promotion())

        assert bot.sent_messages[0]["chat_id"] == "@my_channel"

    def test_chat_id_override(self) -> None:
        bot = FakeTelegramBot()
        service, _ = _make_service(bot=bot, chat_id="@default")

        service.publish(_make_promotion(), chat_id="@override")

        assert bot.sent_messages[0]["chat_id"] == "@override"

    def test_future_scheduled_at_queues(self) -> None:
        bot = FakeTelegramBot()
        service, repo = _make_service(bot=bot)

        post = service.publish(_make_promotion(), scheduled_at=_future())

        assert post.status == PostStatus.QUEUED
        assert post.scheduled_at is not None
        assert repo.count() == 1
        assert bot.sent_messages == []

    def test_past_scheduled_at_sends_now(self) -> None:
        bot = FakeTelegramBot()
        service, _ = _make_service(bot=bot)

        post = service.publish(_make_promotion(), scheduled_at=_future(days=-1))

        assert post.status == PostStatus.SENT
        assert len(bot.sent_messages) == 1

    def test_failure_tracks_status_and_logs(self) -> None:
        bot = FakeTelegramBot(fail_send=True)
        service, repo = _make_service(bot=bot)

        post = service.publish(_make_promotion())

        assert post.status == PostStatus.FAILED
        assert "fake bot configured to fail" in post.error
        assert post.attempts == 1
        assert repo.count() == 1

    def test_publish_embeds_affiliate_url(self) -> None:
        bot = FakeTelegramBot()
        service, repo = _make_service(bot=bot)

        post = service.publish(
            _make_promotion(),
            _make_product(),
            affiliate_url="https://amazon.com.br/dp/B0TEST?tag=auto-20",
        )

        assert post.affiliate_url == "https://amazon.com.br/dp/B0TEST?tag=auto-20"
        assert '<a href="https://amazon.com.br/dp/B0TEST?tag=auto-20">Comprar</a>' in post.text
        assert len(bot.sent_messages) == 1
        assert "Comprar" in bot.sent_messages[0]["text"]

    def test_publish_without_affiliate_url_is_unchanged(self) -> None:
        bot = FakeTelegramBot()
        service, _ = _make_service(bot=bot)

        post = service.publish(_make_promotion(), _make_product())

        assert post.affiliate_url == ""
        assert "Comprar" not in post.text

    def test_queue_post_embeds_affiliate_url(self) -> None:
        service, repo = _make_service()

        post = service.queue_post(
            _make_promotion(),
            _make_product(),
            affiliate_url="https://aff.example/buy",
            scheduled_at=_future(),
        )

        assert post.status == PostStatus.QUEUED
        assert post.affiliate_url == "https://aff.example/buy"
        assert '<a href="https://aff.example/buy">Comprar</a>' in post.text


class TestSendPost:
    def test_sends_existing_queued_post(self) -> None:
        bot = FakeTelegramBot()
        service, repo = _make_service(bot=bot)
        queued = repo.save(
            PromotionPost(promotion_id=7, chat_id="@x", text="queued", status=PostStatus.QUEUED)
        )

        result = service.send_post(queued)

        assert result.status == PostStatus.SENT
        assert result.sent_at is not None
        assert len(bot.sent_messages) == 1
        assert repo.find_by_id(queued.id).status == PostStatus.SENT

    def test_failed_post_increments_attempts(self) -> None:
        bot = FakeTelegramBot(fail_send=True)
        service, repo = _make_service(bot=bot)
        post = repo.save(
            PromotionPost(promotion_id=7, chat_id="@x", text="boom", status=PostStatus.QUEUED)
        )

        result = service.send_post(post)

        assert result.status == PostStatus.FAILED
        assert result.attempts == 1
        result2 = service.send_post(repo.find_by_id(result.id))
        assert result2.attempts == 2


class TestSendDue:
    def test_sends_only_due_queued_posts(self) -> None:
        bot = FakeTelegramBot()
        service, repo = _make_service(bot=bot)
        due = repo.save(
            PromotionPost(promotion_id=1, chat_id="@x", text="due", status=PostStatus.QUEUED)
        )
        repo.save(
            PromotionPost(
                promotion_id=2,
                chat_id="@x",
                text="future",
                status=PostStatus.QUEUED,
                scheduled_at=_future(),
            )
        )

        dispatched = service.send_due()

        assert len(dispatched) == 1
        assert dispatched[0].id == due.id
        assert dispatched[0].status == PostStatus.SENT
        assert len(bot.sent_messages) == 1

    def test_none_queued_dispatches_nothing(self) -> None:
        service, _ = _make_service()
        assert service.send_due() == []

    def test_honors_reference_time(self) -> None:
        bot = FakeTelegramBot()
        service, repo = _make_service(bot=bot)
        scheduled = datetime(2026, 1, 1, tzinfo=timezone.utc)
        repo.save(
            PromotionPost(
                promotion_id=1,
                chat_id="@x",
                text="scheduled",
                status=PostStatus.QUEUED,
                scheduled_at=scheduled,
            )
        )

        dispatched = service.send_due(now=datetime(2025, 1, 1, tzinfo=timezone.utc))
        assert dispatched == []

        dispatched = service.send_due(now=datetime(2026, 2, 1, tzinfo=timezone.utc))
        assert len(dispatched) == 1


class TestStatusSummary:
    def test_counts_by_status(self) -> None:
        service, repo = _make_service()
        repo.save(PromotionPost(promotion_id=1, chat_id="@x", text="a"))
        repo.save(PromotionPost(promotion_id=2, chat_id="@x", text="b"))

        summary = service.status_summary()

        assert summary == {"queued": 2}


class TestPublicationHistory:
    def _make_service_with_history(self, bot=None):
        repo = _InMemoryPostRepo()
        event_repo = _InMemoryEventRepo()
        history = PublicationHistoryService(event_repo)
        service = TelegramPublisherService(
            bot or FakeTelegramBot(),
            repo,
            chat_id="@default",
            history=history,
        )
        return service, repo, event_repo

    def test_send_records_sending_and_sent(self) -> None:
        service, _, event_repo = self._make_service_with_history()

        service.publish(_make_promotion(), _make_product())

        statuses = [e.status.value for e in event_repo.find_by_post(1)]
        assert statuses == ["sending", "sent"]

    def test_failure_records_failed_with_detail(self) -> None:
        bot = FakeTelegramBot(fail_send=True)
        service, _, event_repo = self._make_service_with_history(bot=bot)

        service.publish(_make_promotion())

        events = event_repo.find_by_post(1)
        assert [e.status.value for e in events] == ["sending", "failed"]
        assert events[-1].detail == "fake bot configured to fail"

    def test_queue_records_queued_event(self) -> None:
        service, _, event_repo = self._make_service_with_history()

        service.publish(_make_promotion(), scheduled_at=_future())

        events = event_repo.find_by_post(1)
        assert [e.status.value for e in events] == ["queued"]

    def test_without_history_records_nothing(self) -> None:
        service, repo = _make_service()
        service.publish(_make_promotion(), _make_product())
        assert repo.count() == 1
        # No history service wired: the existing behavior is unchanged.


class TestPublicationRules:
    def _make_service_with_rules(self, **rules) -> tuple[TelegramPublisherService, _InMemoryPostRepo]:
        repo = _InMemoryPostRepo()
        rules_service = PublicationRulesService(**rules)
        service = TelegramPublisherService(
            FakeTelegramBot(),
            repo,
            chat_id="@default",
            rules=rules_service,
        )
        return service, repo

    def test_publish_rejects_when_rules_fail(self) -> None:
        service, repo = self._make_service_with_rules(min_discount_percentage=90)
        with pytest.raises(PublicationRejectedError):
            service.publish(_make_promotion(discount_percentage=10))
        assert repo.count() == 0

    def test_publish_succeeds_when_rules_pass(self) -> None:
        bot = FakeTelegramBot()
        service, repo = self._make_service_with_rules(min_discount_percentage=10, min_quality_score=50)
        service._bot = bot
        post = service.publish(_make_promotion(discount_percentage=50), _make_product(), quality_score=80)
        assert post.status == PostStatus.SENT
        assert repo.count() == 1
        assert len(bot.sent_messages) == 1

    def test_queue_rejects_when_rules_fail(self) -> None:
        service, repo = self._make_service_with_rules(allowed_stores=["Magalu"])
        with pytest.raises(PublicationRejectedError):
            service.queue_post(_make_promotion(), _make_product(store="Amazon"))
        assert repo.count() == 0

    def test_no_rules_does_not_restrict(self) -> None:
        service, repo = _make_service()
        post = service.queue_post(_make_promotion(discount_percentage=0))
        assert post.status == PostStatus.QUEUED
        assert repo.count() == 1

    def test_rejection_is_independent_of_history(self) -> None:
        bot = FakeTelegramBot()
        event_repo = _InMemoryEventRepo()
        rules = PublicationRulesService(min_discount_percentage=90)
        service = TelegramPublisherService(bot, _InMemoryPostRepo(), chat_id="@default", history=PublicationHistoryService(event_repo), rules=rules)
        with pytest.raises(PublicationRejectedError):
            service.publish(_make_promotion(discount_percentage=10))
        assert service._post_repo.count() == 0
        assert event_repo.count() == 0
