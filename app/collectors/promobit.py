"""Promobit (promobit.com.br) deal collector.

Extracts deal data from JSON-LD structured data embedded in the page.
Falls back to HTML parsing if JSON-LD is unavailable.
"""

from __future__ import annotations

import json
import re
from typing import Any

from bs4 import BeautifulSoup, Tag
from loguru import logger

from app.collectors.base import BaseCollector, RawPromotion


class PromobitCollector(BaseCollector):
    """Scrape deals from Promobit."""

    BASE_URL = "https://www.promobit.com.br"
    DEALS_URL = f"{BASE_URL}/ofertas"
    SOURCE_NAME = "promobit"

    def __init__(self, timeout: int = 30) -> None:
        super().__init__(name=self.SOURCE_NAME, timeout=timeout)

    def collect(self) -> list[RawPromotion]:
        """Scrape Promobit deals page.

        Primary: JSON-LD structured data (reliable, structured).
        Fallback: HTML parsing.
        """
        raw_promotions: list[RawPromotion] = []

        try:
            page = self._get(self.DEALS_URL)
            soup = BeautifulSoup(page.text, "html.parser")

            # Primary: extract from JSON-LD structured data
            raw_promotions.extend(self._parse_jsonld(soup))

            # If JSON-LD yielded nothing, try HTML fallback
            if not raw_promotions:
                raw_promotions.extend(self._parse_html(soup))

            logger.info("Promobit: collected {} promotions", len(raw_promotions))
        except Exception:
            logger.exception("Promobit: failed to collect promotions")

        return raw_promotions

    def _parse_jsonld(self, soup: BeautifulSoup) -> list[RawPromotion]:
        """Extract deals from JSON-LD script tags."""
        promotions: list[RawPromotion] = []

        for script in soup.select("script"):
            sid = script.get("id", "")
            if "itemlist" not in sid.lower():
                continue
            try:
                data: dict[str, Any] = json.loads(script.get_text())
            except (json.JSONDecodeError, TypeError):
                continue

            for item in data.get("itemListElement", []):
                try:
                    promo = self._jsonld_item_to_raw(item)
                    if promo is not None:
                        promotions.append(promo)
                except Exception:
                    logger.debug("Promobit: failed to parse JSON-LD item")

        return promotions

    def _jsonld_item_to_raw(self, item: dict[str, Any]) -> RawPromotion | None:
        """Convert a JSON-LD ListItem into a RawPromotion."""
        product = item.get("item", {})
        offers = product.get("offers", [])
        if not offers:
            return None

        offer = offers[0] if isinstance(offers, list) else offers
        name = product.get("name", "").strip()
        if not name:
            return None

        offer_url = offer.get("url", "")
        if offer_url and not offer_url.startswith("http"):
            offer_url = f"{self.BASE_URL}{offer_url}"

        images = product.get("image", [])
        image_url = images[0] if images else ""

        return RawPromotion(
            source=self.SOURCE_NAME,
            title=name,
            product_url=offer_url,
            promotion_url=offer_url,
            image_url=image_url,
            current_price=offer.get("price") or offer.get("lowPrice"),
            original_price=offer.get("highPrice") if isinstance(offer.get("highPrice"), (int, float)) else None,
            currency=offer.get("priceCurrency", "BRL"),
            store=offer.get("seller", {}).get("name", ""),
            category=offer.get("category", ""),
            external_id=str(product.get("sku", "")),
        )

    def _parse_html(self, soup: BeautifulSoup) -> list[RawPromotion]:
        """Fallback: parse HTML deal cards."""
        promotions: list[RawPromotion] = []

        cards = soup.select("article[data-testid='deal-card']")
        if not cards:
            cards = soup.select("article.deal-card")
        if not cards:
            cards = soup.select("div.offer")
        if not cards:
            cards = soup.select("article")

        for card in cards:
            try:
                promo = self._parse_html_card(card)
                if promo is not None:
                    promotions.append(promo)
            except Exception:
                logger.debug("Promobit: failed to parse HTML card, skipping")

        return promotions

    def _parse_html_card(self, card: Tag) -> RawPromotion | None:
        """Parse a single HTML deal card."""
        title = self._extract_text(card, "a.title, h2.title, a[href*='/ofertas/'], h2 a")
        if not title:
            return None

        promotion_url = self._extract_href(card, "a.title, h2.title, a[href*='/ofertas/'], h2 a")
        if promotion_url:
            promotion_url = self._normalise_url(promotion_url)

        image_url = self._extract_attr(card, "img", "src")
        if not image_url:
            image_url = self._extract_attr(card, "img", "data-src")

        store = self._extract_text(card, "span.merchant, span.store, [data-testid='merchant-name']")
        current_price = self._parse_price(
            self._extract_text(card, "span.price, span.thread-price, [data-testid='deal-price']")
        )
        original_price = self._parse_price(
            self._extract_text(card, "span.original-price, del.price")
        )
        discount = self._parse_discount(
            self._extract_text(card, "span.discount, span.badge-discount")
        )
        posted_at = self._parse_datetime(
            self._extract_attr(card, "time", "datetime")
        )
        deal_id = card.get("data-deal-id", "") or card.get("id", "")

        return RawPromotion(
            source=self.SOURCE_NAME,
            title=title.strip(),
            product_url=promotion_url or "",
            promotion_url=promotion_url or "",
            image_url=image_url or "",
            current_price=current_price,
            original_price=original_price,
            discount_percentage=discount,
            store=store or "",
            external_id=str(deal_id),
            posted_at=posted_at,
        )

    @staticmethod
    def _extract_text(parent: Tag, selector: str) -> str:
        el = parent.select_one(selector)
        return el.get_text(strip=True) if el else ""

    @staticmethod
    def _extract_href(parent: Tag, selector: str) -> str:
        el = parent.select_one(selector)
        if el and el.has_attr("href"):
            return str(el["href"])
        return ""

    @staticmethod
    def _extract_attr(parent: Tag, selector: str, attr: str) -> str:
        el = parent.select_one(selector)
        if el and el.has_attr(attr):
            return str(el[attr])
        return ""

    def _normalise_url(self, href: str) -> str:
        if href.startswith("/"):
            return f"{self.BASE_URL}{href}"
        return href

    @staticmethod
    def _parse_price(text: str) -> float | None:
        if not text:
            return None
        cleaned = re.sub(r"[^\d,.]", "", text)
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _parse_discount(text: str) -> float | None:
        if not text:
            return None
        match = re.search(r"(\d+)", text)
        return float(match.group(1)) if match else None

    @staticmethod
    def _parse_datetime(text: str) -> str | None:
        if not text:
            return None
        return text[:19] if len(text) >= 10 else text
