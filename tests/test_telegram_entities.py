"""Tests for the Telegram promotion post entity."""

from datetime import datetime, timezone

from app.telegram.models.promotion_post import PostStatus, PromotionPost


def _make_post(**overrides) -> PromotionPost:
    defaults = {
        "promotion_id": 1,
        "chat_id": "@channel",
        "text": "Test message",
    }
    defaults.update(overrides)
    return PromotionPost(**defaults)


class TestPostStatus:
    def test_status_values(self) -> None:
        assert PostStatus.QUEUED.value == "queued"
        assert PostStatus.SENDING.value == "sending"
        assert PostStatus.SENT.value == "sent"
        assert PostStatus.FAILED.value == "failed"


class TestPromotionPost:
    def test_defaults(self) -> None:
        post = _make_post()
        assert post.id is None
        assert post.status == PostStatus.QUEUED
        assert post.scheduled_at is None
        assert post.sent_at is None
        assert post.telegram_message_id == ""
        assert post.error == ""
        assert post.attempts == 0
        assert post.created_at is not None
        assert post.updated_at is not None

    def test_future_scheduled_at(self) -> None:
        future = datetime.now(timezone.utc)
        post = _make_post(scheduled_at=future)
        assert post.scheduled_at == future

    def test_from_attributes(self) -> None:
        class _Row:
            id = 5
            promotion_id = 2
            chat_id = "@x"
            text = "hello"
            status = PostStatus.SENT
            scheduled_at = None
            sent_at = datetime.now(timezone.utc)
            telegram_message_id = "msg-9"
            error = ""
            attempts = 1
            created_at = datetime.now(timezone.utc)
            updated_at = datetime.now(timezone.utc)

        post = PromotionPost.model_validate(_Row())
        assert post.id == 5
        assert post.status == PostStatus.SENT
        assert post.telegram_message_id == "msg-9"

    def test_status_roundtrip(self) -> None:
        post = _make_post(status=PostStatus.FAILED, error="boom")
        assert post.status == PostStatus.FAILED
        assert post.error == "boom"
