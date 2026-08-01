"""Canonical URL validator.

Checks that the product's canonical store URL (``store_url``) is present,
absolute, HTTP(S), and does not point at a deal aggregator or a URL
shortener. This is a hard gate: an invalid canonical URL receives score 0.
"""

from __future__ import annotations

from urllib.parse import urlparse

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator
from app.services.canonical_url_resolver import AGGREGATOR_DOMAINS, SHORTENER_DOMAINS


def _hostname(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


class CanonicalUrlValidator(QualityValidator):
    """Rejects missing, aggregator or shortener URLs; score 0 on failure."""

    name = "canonical_url"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        url = (product.store_url or "").strip()
        if not url:
            return self._result(
                0,
                "Canonical store URL is missing (resolution pending)",
                metadata={"store_url": product.store_url},
            )

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return self._result(
                0,
                "Canonical store URL is not an absolute http(s) URL",
                metadata={"store_url": url},
            )

        host = _hostname(url)
        if host in AGGREGATOR_DOMAINS:
            return self._result(
                0,
                f"Canonical URL points to deal aggregator '{host}'",
                metadata={"store_url": url, "host": host},
            )

        if host in SHORTENER_DOMAINS:
            return self._result(
                0,
                f"Canonical URL points to a URL shortener '{host}'",
                metadata={"store_url": url, "host": host},
            )

        return self._result(100, "Canonical store URL is valid", metadata={"host": host})
