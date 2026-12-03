"""Marketplace-specific canonical URL strategies (Strategy pattern).

Each strategy knows how to turn the **final** (post-redirect) URL of a given
marketplace into its canonical store form. The ``CanonicalUrlResolver``
picks a strategy based on the URL host and falls back to the generic one.

Adding a new marketplace only requires a new strategy class; existing
consumers of :meth:`CanonicalUrlResolver.resolve` are unchanged.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

# Transient / tracking query params dropped from the canonical URL.
_TRACKING_PARAMS: frozenset[str] = frozenset(
    {
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "fbclid",
        "gclid",
        "dclid",
        "msclkid",
        "mc_cid",
        "mc_eid",
        "igshid",
        "_hsenc",
        "_hsmi",
        "source",
        "ref",
        "ref_",
        "ref_c",
        # Affiliate params are added by the affiliate engine later and are
        # not part of the canonical store URL.
        "tag",
        "linkCode",
        "affiliate_id",
        "matt_tool",
        "aff_id",
        "aff_key",
        "sk",
    }
)

_ASIN_PATTERN = re.compile(r"/(?:dp|gp/product|ASIN|product)/([A-Z0-9]{10})", re.IGNORECASE)


def _normalise_host(url: str) -> tuple[str, str]:
    """Return ``(scheme, netloc)`` lower-cased and with default ports removed."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower() or "https"
    netloc = (parsed.netloc or "").lower()
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    elif scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]
    return scheme, netloc


def _drop_tracking_params(url: str) -> str:
    """Return the URL with tracking params and fragments removed."""
    parsed = urlparse(url)
    scheme, netloc = _normalise_host(url)
    pairs = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=False)
        if key.lower() not in _TRACKING_PARAMS
    ]
    query = urlencode(pairs)
    return urlunparse((scheme, netloc, parsed.path or "/", parsed.params, query, ""))


class BaseResolutionStrategy(ABC):
    """Strategy that canonicalizes a final URL for a specific marketplace."""

    name: str = "base"
    domain_hints: tuple[str, ...] = ()

    def matches(self, url: str) -> bool:
        """Return True when this strategy owns the given URL."""
        host = (urlparse(url).hostname or "").lower()
        return any(hint in host for hint in self.domain_hints)

    @abstractmethod
    def canonicalize(self, url: str) -> str:
        """Return the canonical store URL for ``url``."""


class GenericResolutionStrategy(BaseResolutionStrategy):
    """Fallback strategy: cleans the URL without marketplace rules."""

    name = "generic"

    def matches(self, url: str) -> bool:
        return True

    def canonicalize(self, url: str) -> str:
        return _drop_tracking_params(url)


class AmazonResolutionStrategy(BaseResolutionStrategy):
    """Amazon Associates canonical form: ``/dp/{ASIN}``."""

    name = "amazon"
    domain_hints = (
        "amazon.com.br",
        "amazon.com",
        "amazon.co.uk",
        "amazon.de",
        "amazon.fr",
        "amazon.es",
        "amazon.it",
        "amzn.to",
        "amzn.in",
        "a.co",
    )

    def canonicalize(self, url: str) -> str:
        cleaned = _drop_tracking_params(url)
        match = _ASIN_PATTERN.search(cleaned)
        if not match:
            return cleaned

        scheme, netloc = _normalise_host(cleaned)
        return urlunparse((scheme, netloc, f"/dp/{match.group(1)}", "", "", ""))


class ShopeeResolutionStrategy(BaseResolutionStrategy):
    """Shopee canonical form (path preserved, tracking params dropped)."""

    name = "shopee"
    domain_hints = (
        "shopee.com.br",
        "shopee.com",
        "shopee.sg",
        "shopee.vn",
        "shopee.my",
        "shopee.co.th",
        "shopee.ph",
        "shopee.id",
    )

    def canonicalize(self, url: str) -> str:
        return _drop_tracking_params(url)


class MercadoLivreResolutionStrategy(BaseResolutionStrategy):
    """Mercado Livre canonical form (path preserved, tracking params dropped)."""

    name = "mercadolivre"
    domain_hints = (
        "mercadolivre.com.br",
        "mercadolivre.com",
        "mercadolivre.com.ar",
        "mercadolibre.com",
        "meli.la",
    )

    def canonicalize(self, url: str) -> str:
        return _drop_tracking_params(url)
