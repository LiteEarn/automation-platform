"""Validation service for affiliate links.

Verifies that affiliate links are working correctly by making HTTP requests,
following redirects, and checking that affiliate parameters are preserved.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse, parse_qs

import requests
from loguru import logger

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.services.canonical_url_resolver import AGGREGATOR_DOMAINS


# Affiliate parameter names per provider (checked in final URL)
_PROVIDER_PARAMS: dict[str, list[str]] = {
    "amazon": ["tag"],
    "shopee": ["affiliate_id"],
    "mercadolivre": ["matt_tool"],
    "aliexpress": ["aff_id"],
}

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}


@dataclass
class LinkValidation:
    """Result of validating a single affiliate link."""

    link_id: int
    product_id: int
    provider: str
    affiliate_url: str
    http_status: int = 0
    final_url: str = ""
    param_present: bool = False
    error: str = ""
    latency_ms: float = 0.0
    redirect_count: int = 0

    @property
    def is_valid(self) -> bool:
        """True if link is reachable and affiliate param is present."""
        return (
            self.http_status == 200
            and self.param_present
            and not self.error
        )

    @property
    def is_broken(self) -> bool:
        """True if link returned an error status."""
        return self.http_status >= 400 or self.error != ""

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "link_id": self.link_id,
            "product_id": self.product_id,
            "provider": self.provider,
            "affiliate_url": self.affiliate_url[:80],
            "http_status": self.http_status,
            "final_url": self.final_url[:100],
            "param_present": self.param_present,
            "error": self.error,
            "latency_ms": round(self.latency_ms, 2),
            "redirect_count": self.redirect_count,
        }


@dataclass
class ValidationReport:
    """Aggregated validation results."""

    results: list[LinkValidation] = field(default_factory=list)
    validated_at: float = 0.0

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def valid_count(self) -> int:
        return sum(1 for r in self.results if r.is_valid)

    @property
    def broken_count(self) -> int:
        return sum(1 for r in self.results if r.is_broken)

    @property
    def missing_param_count(self) -> int:
        return sum(1 for r in self.results if not r.param_present and not r.is_broken)

    @property
    def by_provider(self) -> dict[str, list[LinkValidation]]:
        """Group results by provider."""
        grouped: dict[str, list[LinkValidation]] = {}
        for r in self.results:
            grouped.setdefault(r.provider, []).append(r)
        return grouped

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total": self.total,
            "valid": self.valid_count,
            "broken": self.broken_count,
            "missing_param": self.missing_param_count,
            "validated_at": self.validated_at,
        }


class ValidationService:
    """Validates affiliate links by checking HTTP status and affiliate params.

    Makes HEAD requests to each link, follows redirects, and verifies
    that the affiliate tracking parameter is present in the final URL.
    Uses concurrent requests for faster validation.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        max_redirects: int = 5,
        max_workers: int = 10,
    ) -> None:
        self._timeout = timeout
        self._max_redirects = max_redirects
        self._max_workers = max_workers

    def validate_link(self, link: AffiliateLink) -> LinkValidation:
        """Validate a single affiliate link.

        Makes an HTTP HEAD request following redirects and checks
        that the provider's affiliate parameter is in the final URL.
        """
        result = LinkValidation(
            link_id=link.id or 0,
            product_id=link.product_id,
            provider=link.provider,
            affiliate_url=link.affiliate_url,
        )

        if not link.affiliate_url:
            result.error = "Empty affiliate URL"
            return result

        # Validation operates exclusively on the canonical store URL.
        # Links built from aggregator URLs are never validated/trusted.
        if self._is_aggregator(link.original_url):
            result.error = "Aggregator URL (not canonical store URL)"
            return result

        start = time.monotonic()
        try:
            response = requests.head(
                link.affiliate_url,
                timeout=self._timeout,
                allow_redirects=True,
                headers=_HEADERS,
            )
            result.latency_ms = (time.monotonic() - start) * 1000
            result.http_status = response.status_code
            result.final_url = response.url
            result.redirect_count = len(response.history)

            if self._is_aggregator(response.url):
                result.error = "Redirected to aggregator domain"
                return result

            result.param_present = self._check_affiliate_param(
                response.url, link.provider
            )

        except requests.exceptions.Timeout:
            result.latency_ms = (time.monotonic() - start) * 1000
            result.error = "Request timed out"
        except requests.exceptions.ConnectionError as exc:
            result.latency_ms = (time.monotonic() - start) * 1000
            result.error = f"Connection error: {exc}"
        except requests.exceptions.TooManyRedirects:
            result.latency_ms = (time.monotonic() - start) * 1000
            result.error = "Too many redirects"
        except Exception as exc:
            result.latency_ms = (time.monotonic() - start) * 1000
            result.error = f"Unexpected error: {exc}"
            logger.error("Validation: unexpected error for link {}: {}", link.id, exc)

        return result

    def validate_all(
        self,
        links: list[AffiliateLink],
        providers: list[str] | None = None,
    ) -> ValidationReport:
        """Validate multiple affiliate links concurrently.

        Args:
            links: List of affiliate links to validate.
            providers: Optional filter by provider names.
        """
        report = ValidationReport(validated_at=time.time())

        filtered = links
        if providers:
            provider_set = {p.lower() for p in providers}
            filtered = [l for l in links if l.provider.lower() in provider_set]

        with ThreadPoolExecutor(max_workers=self._max_workers) as executor:
            futures = {executor.submit(self.validate_link, link): link for link in filtered}
            for future in as_completed(futures):
                try:
                    result = future.result()
                    report.results.append(result)
                except Exception as exc:
                    link = futures[future]
                    logger.error("Validation failed for link {}: {}", link.id, exc)

        logger.info(
            "Validation complete: {}/{} valid, {} broken, {} missing params",
            report.valid_count, report.total,
            report.broken_count, report.missing_param_count,
        )
        return report

    def _check_affiliate_param(self, url: str, provider: str) -> bool:
        """Check if the affiliate parameter is present in the URL."""
        params_to_check = _PROVIDER_PARAMS.get(provider, [])
        if not params_to_check:
            return True

        parsed = urlparse(url)
        query_params = parse_qs(parsed.query)

        for param in params_to_check:
            if param in query_params and query_params[param][0]:
                return True
        return False

    @staticmethod
    def _is_aggregator(url: str) -> bool:
        """Return True if the URL points to a deal aggregator domain."""
        if not url:
            return False
        host = (urlparse(url).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host in AGGREGATOR_DOMAINS
