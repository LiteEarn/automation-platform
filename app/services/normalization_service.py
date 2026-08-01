"""Normalisation service.

Converts raw scraped data into clean domain entities.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from app.collectors.base import RawPromotion
from app.core.hashing import product_hash, promotion_hash
from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion, PromotionStatus

_STORE_ALIASES: Dict[str, str] = {
    "magazine luiza": "Magazine Luiza",
    "magalu": "Magazine Luiza",
    "americanas": "Americanas",
    "submarino": "Submarino",
    "amazon": "Amazon",
    "amazon brasil": "Amazon",
    "amazon.com.br": "Amazon",
    "casas bahia": "Casas Bahia",
    "extra": "Extra",
    "pao de acucar": "Pao de Acucar",
    "renner": "Renner",
    "centauro": "Centauro",
    "netshoes": "Netshoes",
    "nike": "Nike",
    "adidas": "Adidas",
    "mercado livre": "Mercado Livre",
    "mercadolivre": "Mercado Livre",
    "aliexpress": "AliExpress",
    "shopee": "Shopee",
    "kabum": "KaBuM!",
    "kabum!": "KaBuM!",
    "terabyteshop": "Terabyteshop",
    "pichau": "Pichau",
    "walmart": "Walmart",
}


class NormalizationService:
    """Stateless service that converts :class:`RawPromotion` objects into
    properly normalised :class:`Product` and :class:`Promotion` entities.
    """

    def normalize_batch(self, raw_items: List[RawPromotion]) -> List[Tuple[Product, Promotion]]:
        """Normalise a list of raw promotions.

        Returns pairs of normalised product and promotion. Invalid records
        are silently skipped.
        """
        results: List[Tuple[Product, Promotion]] = []
        for raw in raw_items:
            pair = self.normalize_one(raw)
            if pair is not None:
                results.append(pair)
        return results

    def normalize_one(self, raw: RawPromotion) -> Optional[Tuple[Product, Promotion]]:
        """Normalise a single raw promotion.

        Returns ``None`` when the record is invalid or incomplete.
        """
        title = self._clean_title(raw.title)
        if not title:
            return None

        store = self._normalize_store(raw.store)
        if not store:
            return None

        product_url = self._clean_url(raw.product_url)
        promotion_url = self._clean_url(raw.promotion_url)
        if not product_url or not promotion_url:
            return None

        category = self._normalize_category(raw.category)
        brand = self._clean_brand(raw.brand)

        product = Product(
            external_id=raw.external_id,
            title=title,
            brand=brand,
            category=category,
            store=store,
            product_url=product_url,
            image_url=self._clean_url(raw.image_url),
            hash=product_hash(store, product_url),
        )

        promotion = Promotion(
            product_id=0,
            source=raw.source,
            promotion_url=promotion_url,
            current_price=self._normalise_price(raw.current_price),
            original_price=self._normalise_price(raw.original_price),
            discount_percentage=raw.discount_percentage,
            currency=raw.currency or "BRL",
            posted_at=raw.posted_at,
            status=PromotionStatus.ACTIVE,
            hash="",
        )

        return product, promotion

    def normalize_product(self, raw: RawPromotion) -> Product:
        """Normalise a raw promotion into a Product entity only."""
        title = self._clean_title(raw.title) or "Unknown"
        store = self._normalize_store(raw.store) or "unknown"
        product_url = self._clean_url(raw.product_url) or ""

        return Product(
            external_id=raw.external_id,
            title=title,
            brand=self._clean_brand(raw.brand),
            category=self._normalize_category(raw.category),
            store=store,
            product_url=product_url,
            image_url=self._clean_url(raw.image_url),
            hash=product_hash(store, product_url),
        )

    def normalize_promotion(self, raw: RawPromotion, product_id: int) -> Promotion:
        """Normalise a raw promotion into a Promotion entity with product_id set."""
        promotion_url = self._clean_url(raw.promotion_url) or ""
        posted_at = raw.posted_at or datetime.now(timezone.utc)

        current_price = self._normalise_price(raw.current_price)
        original_price = self._normalise_price(raw.original_price)

        posted_str = posted_at.isoformat() if posted_at else ""
        hash_value = promotion_hash(
            product_id=product_id,
            current_price=current_price or 0.0,
            promotion_url=promotion_url,
            posted_at=posted_str,
        )

        return Promotion(
            product_id=product_id,
            source=raw.source,
            promotion_url=promotion_url,
            current_price=current_price,
            original_price=original_price,
            discount_percentage=raw.discount_percentage,
            currency=raw.currency or "BRL",
            posted_at=posted_at,
            status=PromotionStatus.ACTIVE,
            hash=hash_value,
        )

    @staticmethod
    def compute_promotion_hash(product_id: int, promotion: Promotion) -> str:
        """Compute the deduplication hash for a promotion after the product ID is known."""
        posted_str = promotion.posted_at.isoformat() if promotion.posted_at else ""
        return promotion_hash(
            product_id=product_id,
            current_price=promotion.current_price or 0.0,
            promotion_url=promotion.promotion_url,
            posted_at=posted_str,
        )

    @staticmethod
    def _clean_title(raw_title: str) -> str:
        if not raw_title:
            return ""
        cleaned = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", raw_title)
        cleaned = " ".join(cleaned.split())
        if len(cleaned) > 500:
            cleaned = cleaned[:500].rsplit(" ", 1)[0]
        return cleaned.strip()

    @staticmethod
    def _clean_url(url: str) -> str:
        if not url:
            return ""
        url = url.strip()
        url = re.sub(r"\s+", "", url)
        return url

    @staticmethod
    def _clean_brand(raw_brand: str) -> str:
        if not raw_brand:
            return ""
        return " ".join(raw_brand.split()).strip()

    @staticmethod
    def _normalise_price(price: Optional[float]) -> Optional[float]:
        if price is None:
            return None
        if price < 0:
            return None
        return round(price, 2)

    @staticmethod
    def _normalize_store(raw_store: str) -> str:
        if not raw_store:
            return ""
        normalised = " ".join(raw_store.lower().strip().split())
        return _STORE_ALIASES.get(normalised, normalised)

    @staticmethod
    def _normalize_category(raw_category: str) -> str:
        if not raw_category:
            return ""
        return " ".join(raw_category.lower().strip().split())
