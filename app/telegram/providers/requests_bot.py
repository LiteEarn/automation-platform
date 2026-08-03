"""HTTP Telegram bot backed by the Telegram Bot API."""

from __future__ import annotations

import time
from typing import Callable

import requests

from app.telegram.providers.base import TelegramBot, TelegramSendError

TELEGRAM_API_BASE = "https://api.telegram.org"


class HTTPTelegramBot(TelegramBot):
    """Real Telegram bot that posts messages via the Bot API.

    Sends to ``{api_base}/bot{token}/sendMessage`` with a bounded timeout and
    retries transient/HTTP failures with exponential backoff. The session and
    sleep function are injectable so tests never hit the network.
    """

    def __init__(
        self,
        token: str,
        timeout: float = 15.0,
        max_retries: int = 3,
        session: requests.Session | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        api_base: str = TELEGRAM_API_BASE,
    ) -> None:
        if not token:
            raise ValueError("Telegram bot token is required")
        self._token = token
        self._timeout = timeout
        self._max_retries = max_retries
        self._session = session or requests.Session()
        self._sleep_fn = sleep_fn
        self._api_base = api_base.rstrip("/")

    @property
    def bot_name(self) -> str:
        return "http"

    def send_message(self, chat_id: str, text: str, parse_mode: str = "") -> str:
        """Send *text* to *chat_id*, retrying on failure."""
        url = f"{self._api_base}/bot{self._token}/sendMessage"
        payload: dict = {"chat_id": chat_id, "text": text}
        if parse_mode:
            payload["parse_mode"] = parse_mode

        last_error: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                response = self._session.post(url, json=payload, timeout=self._timeout)
                if response.status_code != 200:
                    raise TelegramSendError(
                        f"Telegram API HTTP {response.status_code}: {response.text[:200]}"
                    )
                data = response.json()
                if not data.get("ok"):
                    raise TelegramSendError(
                        f"Telegram API error: {data.get('description', 'unknown')}"
                    )
                return str(data["result"]["message_id"])
            except TelegramSendError as exc:
                last_error = exc
            except Exception as exc:  # noqa: BLE001 - any transport error becomes a send error
                last_error = exc
            if attempt < self._max_retries:
                self._sleep_fn(min(2 ** (attempt - 1), 8.0))
        raise TelegramSendError(f"sendMessage failed after {self._max_retries} attempts: {last_error}")

    def health(self) -> dict:
        return {
            "bot": "http",
            "configured": bool(self._token),
            "reachable": self._token != "",
        }
