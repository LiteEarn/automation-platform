"""Gatry (gatry.com) deal collector.

Scrapes the promotions page and extracts deal data from HTML articles.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag
from loguru import logger

from app.collectors.base import BaseCollector, RawPromotion


class GatryCollector(BaseCollector):
    """Scrape deals from Gatry."""

    BASE_URL = "https://gatry.com"
    DEALS_URL = f"{BASE_URL}/promocoes"
    SOURCE_NAME = "gatry"

    def __init__(self, timeout: int = 30) -> None:
        super().__init__(name=self.SOURCE_NAME, timeout=timeout)

    def collect(self) -> list[RawPromotion]:
        """Scrape Gatry promotions page."""
        raw_promotions: list[RawPromotion] = []

        try:
            page = self._get(self.DEALS_URL)
            soup = BeautifulSoup(page.text, "html.parser")
            raw_promotions.extend(self._parse_listing(soup))
            logger.info("Gatry: collected {} promotions", len(raw_promotions))
        except Exception:
            logger.exception("Gatry: failed to collect promotions")

        return raw_promotions

    def _parse_listing(self, soup: BeautifulSoup) -> list[RawPromotion]:
        """Parse the deals listing page."""
        promotions: list[RawPromotion] = []

        deal_cards = soup.select("article")

        for card in deal_cards:
            try:
                promo = self._parse_card(card)
                if promo is not None:
                    promotions.append(promo)
            except Exception:
                logger.debug("Gatry: failed to parse card, skipping")

        return promotions

    def _parse_card(self, card: Tag) -> RawPromotion | None:
        """Parse a single deal card into a RawPromotion."""
        all_links = card.select("a[href]")

        title = ""
        product_url = ""
        store = ""

        for a in all_links:
            href = a.get("href", "")
            txt = a.get_text(strip=True)
            if not txt or len(txt) < 5:
                continue

            if not title and not href.startswith("/usuarios") and not href.startswith("/promocoes"):
                title = txt
                product_url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

            if "ir para" in txt.lower() or any(
                store_name in txt.lower()
                for store_name in ["amazon", "mercado", "magalu", "shopee", "aliexpress"]
            ):
                store = re.sub(r"^Ir para\s*", "", txt, flags=re.IGNORECASE).strip()

        if not title:
            return None

        current_price = self._extract_price(card)
        image_url = self._extract_image(card)

        return RawPromotion(
            source=self.SOURCE_NAME,
            title=title,
            product_url=product_url,
            promotion_url=product_url,
            image_url=image_url,
            current_price=current_price,
            store=store,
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

    def _extract_image(self, card: Tag) -> str:
        """Extract the first image URL from the card."""
        img = card.select_one("img[src]")
        if img:
            return img.get("src", "")
        img = card.select_one("img[data-src]")
        if img:
            return img.get("data-src", "")
        return ""
