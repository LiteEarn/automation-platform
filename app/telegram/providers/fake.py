"""Deterministic fake Telegram bot for tests and dry-run mode."""

from __future__ import annotations

from app.telegram.providers.base import TelegramBot, TelegramSendError


class FakeTelegramBot(TelegramBot):
    """In-memory bot that never touches the network.

    Records every sent message so tests can assert on it, and can be
    configured to fail so failure paths are exercised deterministically.
    """

    def __init__(self, fail_send: bool = False) -> None:
        self.fail_send = fail_send
        self.sent_messages: list[dict] = []

    @property
    def bot_name(self) -> str:
        return "fake"

    def send_message(self, chat_id: str, text: str, parse_mode: str = "") -> str:
        """Record the message (or raise when configured to fail)."""
        if self.fail_send:
            raise TelegramSendError("fake bot configured to fail")
        self.sent_messages.append({"chat_id": chat_id, "text": text, "parse_mode": parse_mode})
        return f"msg-{len(self.sent_messages)}"

    def health(self) -> dict:
        return {"bot": "fake", "configured": True, "reachable": True}
