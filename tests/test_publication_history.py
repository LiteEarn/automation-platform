"""Tests for the PublicationEvent entity and PublicationHistoryService."""

import pytest

from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.models.publication_event import PublicationEvent
from app.telegram.services.publication_history import PublicationHistoryService


class TestPublicationEvent:
    def test_create_event(self) -> None:
        event = PublicationEvent(post_id=3, promotion_id=7, status=PostStatus.SENT)
        assert event.post_id == 3
        assert event.promotion_id == 7
        assert event.status == PostStatus.SENT

    def test_defaults(self) -> None:
        event = PublicationEvent(post_id=3, promotion_id=7, status=PostStatus.QUEUED)
        assert event.id is None
        assert event.detail == ""
        assert event.created_at is not None

    def test_from_attributes(self) -> None:
        event = PublicationEvent.model_validate(
            {
                "id": 1,
                "post_id": 3,
                "promotion_id": 7,
                "status": "failed",
                "detail": "boom",
            }
        )
        assert event.id == 1
        assert event.status == PostStatus.FAILED
        assert event.detail == "boom"


class _FakeEventRepo:
    """In-memory PublicationEventRepository stub."""

    def __init__(self) -> None:
        self._next_id = 1
        self._rows: list[PublicationEvent] = []

    def save(self, event: PublicationEvent) -> PublicationEvent:
        saved = event.model_copy(update={"id": self._next_id})
        self._next_id += 1
        self._rows.append(saved)
        return saved

    def find_by_post(self, post_id: int) -> list[PublicationEvent]:
        return [e for e in self._rows if e.post_id == post_id]

    def find_by_promotion(self, promotion_id: int) -> list[PublicationEvent]:
        return [e for e in self._rows if e.promotion_id == promotion_id]

    def find_all(self, limit: int | None = None) -> list[PublicationEvent]:
        rows = sorted(self._rows, key=lambda e: e.id, reverse=True)
        return rows[:limit] if limit is not None else rows

    def count(self) -> int:
        return len(self._rows)

    def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for e in self._rows:
            counts[e.status.value] = counts.get(e.status.value, 0) + 1
        return counts


def _make_post(**overrides) -> PromotionPost:
    defaults = {
        "id": 3,
        "promotion_id": 7,
        "chat_id": "@x",
        "text": "post",
    }
    defaults.update(overrides)
    return PromotionPost(**defaults)


class TestPublicationHistoryService:
    def test_record_creates_event(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        event = service.record(_make_post(), PostStatus.SENT)
        assert event.id == 1
        assert event.post_id == 3
        assert event.promotion_id == 7
        assert event.status == PostStatus.SENT
        assert repo.count() == 1

    def test_record_with_detail(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        event = service.record(_make_post(), PostStatus.FAILED, detail="network down")
        assert event.detail == "network down"

    def test_record_unsaved_post_raises(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        with pytest.raises(ValueError, match="unsaved post"):
            service.record(_make_post(id=None), PostStatus.SENT)

    def test_history_for_post(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        service.record(_make_post(id=1, promotion_id=7), PostStatus.QUEUED)
        service.record(_make_post(id=1, promotion_id=7), PostStatus.SENT)
        service.record(_make_post(id=2, promotion_id=8), PostStatus.QUEUED)
        history = service.history_for_post(1)
        assert [e.status for e in history] == [PostStatus.QUEUED, PostStatus.SENT]

    def test_history_for_promotion(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        service.record(_make_post(id=1, promotion_id=7), PostStatus.QUEUED)
        service.record(_make_post(id=2, promotion_id=8), PostStatus.QUEUED)
        assert len(service.history_for_promotion(8)) == 1

    def test_recent_returns_newest_first_with_limit(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        for i in range(5):
            service.record(_make_post(id=i, promotion_id=i), PostStatus.QUEUED)
        recent = service.recent(limit=2)
        assert [e.id for e in recent] == [5, 4]

    def test_count_and_count_by_status(self) -> None:
        repo = _FakeEventRepo()
        service = PublicationHistoryService(repo)
        service.record(_make_post(), PostStatus.QUEUED)
        service.record(_make_post(), PostStatus.SENT)
        assert service.count() == 2
        assert service.count_by_status() == {"queued": 1, "sent": 1}
