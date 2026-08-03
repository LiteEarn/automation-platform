"""Affiliate eligibility validator.

Determines whether a product can realistically be monetized through the
affiliate engine. A product is eligible when it has a canonical store URL
that is not a deal aggregator or a shortener. Store coverage by an
affiliate program is a warning, not a failure, because the eligibility set
grows over time.
"""

from __future__ import annotations

from urllib.parse import urlparse

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator
from app.services.canonical_url_resolver import AGGREGATOR_DOMAINS, SHORTENER_DOMAINS

# Provider domains currently covered by the affiliate engine.
_PROVIDER_MARKERS: dict[str, str] = {
    "amazon": "amazon",
    "shopee": "shopee",
    "mercadolivre": "mercadolivre",
    "aliexpress": "aliexpress",
}


def _hostname(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


class AffiliateEligibilityValidator(QualityValidator):
    """Evaluates whether the product is eligible for affiliate generation."""

    name = "affiliate_eligibility"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        url = (product.store_url or "").strip()
        if not url:
            return self._result(
                0,
                "Product has no canonical store URL; not eligible for affiliate generation",
            )

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return self._result(
                0,
                "Product store URL is not a valid http(s) URL; not affiliate-eligible",
            )

        host = _hostname(url)
        if host in AGGREGATOR_DOMAINS:
            return self._result(
                0,
                f"Product store URL is a deal aggregator '{host}'; not affiliate-eligible",
            )

        warnings: list[str] = []
        if host in SHORTENER_DOMAINS:
            warnings.append("Store URL is a shortener that should be resolved first")

        provider = self._provider_for_host(host)
        if provider is None:
            warnings.append(f"Store host '{host}' is not covered by an affiliate program")

        if warnings:
            return self._result(70, "Product is affiliate-eligible with warnings", warnings=warnings)

        return self._result(100, "Product is eligible for affiliate generation")

    @staticmethod
    def _provider_for_host(host: str) -> str | None:
        for marker, provider in _PROVIDER_MARKERS.items():
            if marker in host:
                return provider
        return None
