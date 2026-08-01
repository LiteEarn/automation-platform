"""Pelando (pelando.com.br) deal collector.

Scrapes the hot deals page and extracts deal data from HTML cards.

NOTE: Pelando uses Cloudflare anti-bot protection that blocks automated
HTTP requests. This collector may fail with 403 errors. Consider
disabling it in config.yaml if it consistently fails.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag
from loguru import logger
from requests.exceptions import HTTPError

from app.collectors.base import BaseCollector, RawPromotion


class PelandoCollector(BaseCollector):
    """Scrape deals from Pelando."""

    BASE_URL = "https://www.pelando.com.br"
    DEALS_URL = f"{BASE_URL}/mais-quentes"
    SOURCE_NAME = "pelando"

    PELANDO_HEADERS = {
        "Referer": "https://www.google.com.br/",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "cross-site",
        "Sec-Ch-Ua": '"Chromium";v="125", "Not.A/Brand";v="24", "Google Chrome";v="125"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
    }

    def __init__(self, timeout: int = 30) -> None:
        super().__init__(name=self.SOURCE_NAME, timeout=timeout)
        self._session.headers.update(self.PELANDO_HEADERS)

    def collect(self) -> list[RawPromotion]:
        """Scrape Pelando hot deals page."""
        raw_promotions: list[RawPromotion] = []

        try:
            page = self._get(self.DEALS_URL)
            soup = BeautifulSoup(page.text, "html.parser")
            raw_promotions.extend(self._parse_listing(soup))
            logger.info("Pelando: collected {} promotions", len(raw_promotions))
        except HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else 0
            if status_code == 403:
                logger.warning(
                    "Pelando: access blocked by Cloudflare (HTTP 403). "
                    "Consider disabling this collector in config.yaml."
                )
            else:
                logger.error("Pelando: HTTP error {}: {}", status_code, exc)
        except Exception as exc:
            logger.error("Pelando: failed to collect promotions: {}", exc)

        return raw_promotions

    def _parse_listing(self, soup: BeautifulSoup) -> list[RawPromotion]:
        """Parse the deals listing page."""
        promotions: list[RawPromotion] = []

        deal_cards = soup.select("div[class*=deal-card]")
        if not deal_cards:
            deal_cards = soup.select("div[class*=thread]")

        for card in deal_cards:
            try:
                promo = self._parse_card(card)
                if promo is not None:
                    promotions.append(promo)
            except Exception:
                logger.debug("Pelando: failed to parse card, skipping")

        return promotions

    def _parse_card(self, card: Tag) -> RawPromotion | None:
        """Parse a single deal card into a RawPromotion."""
        title_el = card.select_one("h3 a")
        if not title_el:
            return None

        title = title_el.get_text(strip=True)
        if not title:
            return None

        href = title_el.get("href", "")
        if not href or not isinstance(href, str):
            return None

        promotion_url = self._normalise_url(href)

        img_el = card.select_one("img")
        image_url = ""
        if img_el:
            image_url = img_el.get("src", "") or img_el.get("data-src", "")

        store_el = card.select_one("strong")
        store = store_el.get_text(strip=True) if store_el else ""

        current_price = self._extract_price(card)

        posted_at = None
        time_el = card.select_one("time")
        if time_el:
            posted_at = self._parse_datetime(time_el.get("datetime", ""))

        deal_id = ""
        link_el = card.select_one("a[data-deal-id]")
        if link_el:
            deal_id = str(link_el.get("data-deal-id", ""))

        return RawPromotion(
            source=self.SOURCE_NAME,
            title=title,
            product_url=promotion_url,
            promotion_url=promotion_url,
            image_url=image_url,
            current_price=current_price,
            store=store,
            external_id=deal_id,
            posted_at=posted_at,
        )

    def _extract_price(self, card: Tag) -> float | None:
        """Extract price from card text."""
        all_text = card.get_text(" ")
        match = re.search(r"R\$\s*([\d.,]+)", all_text)
        if not match:
            return None
        cleaned = match.group(1).replace(".", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _normalise_url(self, href: str) -> str:
        if href.startswith("/"):
            return f"{self.BASE_URL}{href}"
        return href

    @staticmethod
    def _parse_datetime(text: str) -> str | None:
        if not text:
            return None
        return text[:19] if len(text) >= 10 else text
