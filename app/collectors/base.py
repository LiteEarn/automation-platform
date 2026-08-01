"""Base types and abstract collector for the collectors package.

This module defines:

- :class:`RawPromotion` -- the un-normalised data payload returned by
  every collector.
- :class:`BaseCollector` -- the abstract interface that every source
  collector must implement.

Collector rules:
    - Collectors must **not** touch the database.
    - Collectors must **not** perform any AI or affiliate-link generation.
    - Collectors return a list of :class:`RawPromotion` objects.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

import requests
from loguru import logger
from pydantic import BaseModel


# ------------------------------------------------------------------
# Raw data contract
# ------------------------------------------------------------------

class RawPromotion(BaseModel):
    """Un-normalised deal information extracted by a collector.

    This is the **only** data structure that collectors return.
    Collectors must **not** import any domain entity or repository type.
    """

    source: str
    title: str
    product_url: str = ""
    promotion_url: str = ""
    image_url: str = ""
    current_price: float | None = None
    original_price: float | None = None
    discount_percentage: float | None = None
    currency: str = "BRL"
    brand: str = ""
    category: str = ""
    store: str = ""
    external_id: str = ""
    posted_at: datetime | None = None
    extra: dict[str, Any] = {}


# ------------------------------------------------------------------
# Abstract collector
# ------------------------------------------------------------------

class BaseCollector(ABC):
    """Abstract collector interface.

    Parameters
    ----------
    name:
        Human-readable name for this collector (e.g. ``"promobit"``).
    timeout:
        HTTP request timeout in seconds.
    """

    DEFAULT_HEADERS: dict[str, str] = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    def __init__(self, name: str, timeout: int = 30) -> None:
        self._name = name
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(self.DEFAULT_HEADERS)

    @property
    def name(self) -> str:
        """Human-readable collector name."""
        return self._name

    @property
    def source_name(self) -> str:
        """Source identifier used in domain entities (same as name)."""
        return self._name

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------

    def _get(self, url: str) -> requests.Response:
        """Perform a GET request and raise for HTTP errors.

        Logs the request at DEBUG level and any failure at ERROR level.
        """
        logger.debug("GET {}", url)
        response = self._session.get(url, timeout=self._timeout)
        response.raise_for_status()
        return response

    # ------------------------------------------------------------------
    # Public contract
    # ------------------------------------------------------------------

    @abstractmethod
    def collect(self) -> list[RawPromotion]:
        """Scrape the source and return all discovered raw promotions.

        Implementations must never raise -- they should catch
        exceptions internally, log them, and return whatever data was
        successfully extracted.
        """

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self._name!r}>"
