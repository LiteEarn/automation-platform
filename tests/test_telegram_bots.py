"""Tests for the Telegram bot implementations."""

import pytest
from unittest.mock import MagicMock

from app.telegram.providers.fake import FakeTelegramBot
from app.telegram.providers.requests_bot import HTTPTelegramBot, TelegramSendError


class TestFakeTelegramBot:
    def test_sends_and_records_message(self) -> None:
        bot = FakeTelegramBot()
        message_id = bot.send_message("@channel", "hello", parse_mode="HTML")

        assert message_id == "msg-1"
        assert bot.sent_messages == [
            {"chat_id": "@channel", "text": "hello", "parse_mode": "HTML"}
        ]

    def test_failure_raises_send_error(self) -> None:
        bot = FakeTelegramBot(fail_send=True)
        with pytest.raises(TelegramSendError):
            bot.send_message("@channel", "hello")

    def test_health(self) -> None:
        assert FakeTelegramBot().health()["configured"] is True


class TestHTTPTelegramBot:
    def test_requires_token(self) -> None:
        with pytest.raises(ValueError):
            HTTPTelegramBot(token="")

    def test_send_message_success(self) -> None:
        session = MagicMock()
        session.post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"ok": True, "result": {"message_id": 42}},
        )
        bot = HTTPTelegramBot("tok", session=session, max_retries=2, sleep_fn=lambda _: None)

        message_id = bot.send_message("@channel", "text", parse_mode="HTML")

        assert message_id == "42"
        assert session.post.call_count == 1
        url = session.post.call_args.args[0]
        assert url.endswith("/bottok/sendMessage")

    def test_send_message_http_error_retries_then_raises(self) -> None:
        session = MagicMock()
        session.post.return_value = MagicMock(status_code=400, text="bad request")
        bot = HTTPTelegramBot("tok", session=session, max_retries=3, sleep_fn=lambda _: None)

        with pytest.raises(TelegramSendError):
            bot.send_message("@channel", "text")

        assert session.post.call_count == 3

    def test_send_message_api_ok_false_raises(self) -> None:
        session = MagicMock()
        session.post.return_value = MagicMock(
            status_code=200,
            json=lambda: {"ok": False, "description": "chat not found"},
        )
        bot = HTTPTelegramBot("tok", session=session, max_retries=2, sleep_fn=lambda _: None)

        with pytest.raises(TelegramSendError, match="chat not found"):
            bot.send_message("@channel", "text")

    def test_transport_error_retries(self) -> None:
        session = MagicMock()
        session.post.side_effect = [RuntimeError("timeout"), MagicMock(
            status_code=200,
            json=lambda: {"ok": True, "result": {"message_id": 1}},
        )]
        bot = HTTPTelegramBot("tok", session=session, max_retries=2, sleep_fn=lambda _: None)

        assert bot.send_message("@channel", "text") == "1"
        assert session.post.call_count == 2

    def test_health(self) -> None:
        assert HTTPTelegramBot("tok", session=MagicMock()).health()["configured"] is True
