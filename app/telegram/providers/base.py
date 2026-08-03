"""Abstract Telegram bot contract.

Every Telegram integration goes through this contract so that tests and the
CLI can swap the real HTTP bot for a deterministic fake. Implementations must
know nothing about collectors, promotions or scheduling.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class TelegramSendError(Exception):
    """Raised when a Telegram bot cannot deliver a message."""


class TelegramBot(ABC):
    """Abstract contract for sending messages through a Telegram bot."""

    @property
    @abstractmethod
    def bot_name(self) -> str:
        """Unique identifier for this bot implementation."""

    @abstractmethod
    def send_message(
        self,
        chat_id: str,
        text: str,
        parse_mode: str = "",
    ) -> str:
        """Send a text message to *chat_id*.

        Args:
            chat_id: Target Telegram chat/channel id.
            text: The message body.
            parse_mode: Telegram parse mode (``HTML``, ``Markdown`` or empty).

        Returns:
            The Telegram message id as a string.

        Raises:
            TelegramSendError: if the message could not be delivered.
        """

    @abstractmethod
    def health(self) -> dict:
        """Return a health report for this bot.

        Returns:
            Dict with at least ``configured`` and ``reachable`` keys.
        """
