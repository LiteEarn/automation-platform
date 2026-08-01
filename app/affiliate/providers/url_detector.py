"""URL detection and provider resolution.

Detects the affiliate provider from a product URL based on domain patterns.
Supports full domains, subdomains, and short URL domains.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse


_PROVIDER_PATTERNS: dict[str, list[str]] = {
    "amazon": [
        r"(?:www\.)?amazon\.com\.br",
        r"(?:www\.)?amazon\.com",
        r"(?:www\.)?amazon\.co\.uk",
        r"(?:www\.)?amazon\.de",
        r"(?:www\.)?amazon\.fr",
        r"(?:www\.)?amazon\.es",
        r"(?:www\.)?amazon\.it",
        r"amzn\.to",
        r"amzn\.in",
        r"a\.co",
    ],
    "shopee": [
        r"(?:www\.)?shopee\.com\.br",
        r"(?:www\.)?shopee\.com",
        r"(?:www\.)?shopee\.sg",
        r"(?:www\.)?shopee\.vn",
        r"(?:www\.)?shopee\.my",
        r"(?:www\.)?shopee\.co\.th",
        r"(?:www\.)?shopee\.ph",
        r"(?:www\.)?shopee\.id",
        r"s\.shopee\.com\.br",
        r"s\.shopee\.com\.sg",
    ],
    "mercadolivre": [
        r"(?:www\.)?mercadolivre\.com\.br",
        r"(?:www\.)?mercadolivre\.com",
        r"(?:www\.)?mercadolivre\.com\.ar",
        r"(?:www\.)?mercadolivre\.com\.mx",
        r"(?:www\.)?mercadolivre\.com\.co",
        r"(?:www\.)?mercadolivre\.com\.cl",
        r"(?:www\.)?mercadolivre\.com\.uy",
        r"(?:www\.)?mercadolivre\.com\.pe",
        r"meli\.la",
        r"mercadopago\.com\.br",
    ],
    "aliexpress": [
        r"(?:www\.)?aliexpress\.com",
        r"(?:pt|es|fr|de|it|ru|ja|ko|ar)\.aliexpress\.com",
        r"(?:www\.)?aliexpress\.us",
        r"(?:www\.)?aliexpress\.ru",
    ],
}


class URLDetector:
    """Detects the affiliate provider from a product URL.

    Supports full domains, subdomains, short URLs, and international variants.
    """

    def __init__(self, patterns: dict[str, list[str]] | None = None) -> None:
        self._patterns = patterns or _PROVIDER_PATTERNS
        self._compiled: dict[str, list[re.Pattern]] = {}
        for provider, pats in self._patterns.items():
            self._compiled[provider] = [re.compile(p, re.IGNORECASE) for p in pats]

    def detect(self, url: str) -> str | None:
        """Detect the provider from a URL.

        Returns the provider name (e.g. 'amazon') or None if no match.
        """
        if not url:
            return None

        parsed = urlparse(url)
        host = parsed.hostname or ""
        if not host:
            return None

        full = f"{host}{parsed.path}"

        for provider, compiled_patterns in self._compiled.items():
            for pattern in compiled_patterns:
                if pattern.search(full):
                    return provider

        return None

    def detect_product(self, product_url: str) -> str | None:
        """Detect provider from a product URL (alias for detect)."""
        return self.detect(product_url)

    def get_supported_providers(self) -> list[str]:
        """Return list of providers with URL patterns."""
        return list(self._patterns.keys())

    def get_patterns(self, provider: str) -> list[str]:
        """Return URL patterns for a specific provider."""
        return list(self._patterns.get(provider, []))
