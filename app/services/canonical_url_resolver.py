"""Canonical URL resolution service.

Resolves deal-aggregator, shortened and redirect URLs to the canonical
store URL **before** a product is persisted.

The service is deliberately decoupled from collectors: it only receives a
URL and returns a :class:`ResolutionResult`. It can be reused anywhere
(collection pipeline, affiliate engine, validation, etc.).

Architecture:
- **Strategy pattern** — marketplace-specific canonicalization lives in
  :mod:`app.services.url_resolution_strategies`; the resolver selects a
  strategy from the final URL host.
- **TTL cache** — canonical results are cached to avoid re-resolving the
  same URL on future collections.
- **Retry policy** — transient HTTP/network failures are retried with
  exponential backoff before a resolution is marked as pending.
- **Metrics** — the resolver tracks resolved/failed/cached/timeouts/
  redirect loops/invalid URLs/aggregator URLs and the average resolution
  time via :meth:`get_metrics`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from loguru import logger

from app.services.url_resolution_strategies import (
    AmazonResolutionStrategy,
    BaseResolutionStrategy,
    GenericResolutionStrategy,
    MercadoLivreResolutionStrategy,
    ShopeeResolutionStrategy,
)

# Deal aggregators whose URLs are never persisted as the main product URL.
AGGREGATOR_DOMAINS: frozenset[str] = frozenset(
    {
        "promobit.com.br",
        "gatry.com",
        "pelando.com.br",
    }
)

# Known URL shorteners that always need to be followed before the final
# URL can be considered canonical.
SHORTENER_DOMAINS: frozenset[str] = frozenset(
    {
        "amzn.to",
        "a.co",
        "amzn.in",
        "meli.la",
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "is.gd",
        "ow.ly",
        "rebrand.ly",
        "cutt.ly",
        "s.shopee.com.br",
    }
)

_REDIRECT_STATUS_CODES: frozenset[int] = frozenset({301, 302, 303, 307, 308})

# Statuses where HEAD is often rejected and GET should be tried.
_HEAD_UNSUPPORTED_STATUS_CODES: frozenset[int] = frozenset({403, 405, 406, 501})

_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

_DEFAULT_STRATEGIES: tuple[BaseResolutionStrategy, ...] = (
    AmazonResolutionStrategy(),
    ShopeeResolutionStrategy(),
    MercadoLivreResolutionStrategy(),
)


@dataclass
class ResolutionResult:
    """Outcome of a canonical URL resolution attempt."""

    original_url: str
    resolved_url: str
    redirect_count: int
    elapsed_ms: float
    is_canonical: bool
    error: str = ""
    reason: str = "ok"
    domain: str = ""

    @property
    def ok(self) -> bool:
        """True when the URL was resolved to a canonical store URL."""
        return self.is_canonical and not self.error


@dataclass
class ResolverMetrics:
    """Counters tracked by :class:`CanonicalUrlResolver`."""

    resolved: int = 0
    failed: int = 0
    cached: int = 0
    timeouts: int = 0
    redirect_loops: int = 0
    invalid_urls: int = 0
    aggregator_urls: int = 0
    connection_errors: int = 0
    too_many_redirects: int = 0
    request_failed: int = 0
    _total_time: float = 0.0
    _attempts: int = 0

    @property
    def average_resolution_time(self) -> float:
        """Mean resolution time in milliseconds (excludes cache hits)."""
        return (self._total_time / self._attempts) if self._attempts else 0.0

    def record(self, result: "ResolutionResult") -> None:
        """Record the outcome of one resolution attempt."""
        self._attempts += 1
        self._total_time += result.elapsed_ms

        if result.is_canonical:
            self.resolved += 1
            return

        self.failed += 1
        reason = result.reason
        if reason == "timeout":
            self.timeouts += 1
        elif reason == "redirect_loop":
            self.redirect_loops += 1
        elif reason == "invalid_url":
            self.invalid_urls += 1
        elif reason == "aggregator":
            self.aggregator_urls += 1
        elif reason == "connection_error":
            self.connection_errors += 1
        elif reason == "too_many_redirects":
            self.too_many_redirects += 1
        elif reason == "request_failed":
            self.request_failed += 1

    def to_dict(self) -> dict[str, Any]:
        """Return the metrics as a plain dictionary."""
        return {
            "resolved": self.resolved,
            "failed": self.failed,
            "cached": self.cached,
            "timeouts": self.timeouts,
            "redirect_loops": self.redirect_loops,
            "invalid_urls": self.invalid_urls,
            "aggregator_urls": self.aggregator_urls,
            "average_resolution_time": round(self.average_resolution_time, 4),
        }


class ResolutionError(Exception):
    """Raised when a URL cannot be resolved to a canonical store URL."""

    reason = "request_failed"


class ResolutionNetworkError(ResolutionError):
    """Raised on transient network failures (timeout, connection error)."""

    reason = "connection_error"


class ResolutionTimeout(ResolutionNetworkError):
    """Raised when a request times out."""

    reason = "timeout"


class ResolutionConnectionError(ResolutionNetworkError):
    """Raised when a connection cannot be established."""

    reason = "connection_error"


class ResolutionRedirectLoop(ResolutionError):
    """Raised when the redirect chain loops."""

    reason = "redirect_loop"


class ResolutionTooManyRedirects(ResolutionError):
    """Raised when the maximum number of redirects is exceeded."""

    reason = "too_many_redirects"


class CanonicalUrlResolver:
    """Resolve a URL to its canonical store form.

    Steps:
    1. Check the TTL cache.
    2. Validate that the input is an absolute HTTP(S) URL.
    3. Follow redirects (301/302/303/307/308) manually with retries and
       exponential backoff for transient network failures.
    4. Canonicalize the final URL through the matching marketplace strategy.
    5. Reject URLs whose final destination is still a deal aggregator.
    6. Store the canonical result in the cache and update metrics.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        max_redirects: int = 5,
        session: requests.Session | None = None,
        cache_ttl: float = 3600.0,
        max_cache_size: int = 10000,
        max_retries: int = 2,
        retry_backoff: float = 0.5,
        strategies: list[BaseResolutionStrategy] | None = None,
    ) -> None:
        self._timeout = timeout
        self._max_redirects = max_redirects
        self._session = session or requests.Session()
        self._session.headers.update(_HEADERS)

        self._cache_ttl = cache_ttl
        self._max_cache_size = max_cache_size
        self._cache: dict[str, tuple[float, ResolutionResult]] = {}

        self._max_retries = max_retries
        self._retry_backoff = retry_backoff

        self._strategies = strategies or list(_DEFAULT_STRATEGIES)
        self._generic_strategy = GenericResolutionStrategy()

        self._metrics = ResolverMetrics()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def resolve(self, url: str) -> ResolutionResult:
        """Resolve ``url`` to its canonical store form.

        Returns a :class:`ResolutionResult`; never raises for expected
        failures (invalid URL, timeout, aggregator destination, etc.).
        """
        key = url.strip() if url else ""

        cached = self._cache_get(key)
        if cached is not None:
            self._metrics.cached += 1
            return cached

        start = time.monotonic()
        result = self._resolve_inner(key, start)
        self._metrics.record(result)

        if result.is_canonical:
            self._cache_put(key, result)

        return result

    def get_metrics(self) -> ResolverMetrics:
        """Return the resolver metrics (counters + averages)."""
        return self._metrics

    def get_metrics_dict(self) -> dict[str, Any]:
        """Return the resolver metrics as a plain dictionary."""
        return self._metrics.to_dict()

    def reset_metrics(self) -> None:
        """Reset all tracked metrics."""
        self._metrics = ResolverMetrics()

    def clear_cache(self) -> None:
        """Drop every cached resolution."""
        self._cache.clear()

    # ------------------------------------------------------------------
    # Resolution flow
    # ------------------------------------------------------------------

    def _resolve_inner(self, url: str, start: float) -> ResolutionResult:
        if not url:
            return self._fail(url, "URL is empty", start, "invalid_url")

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return self._fail(url, "URL is not an absolute http(s) URL", start, "invalid_url")

        try:
            final_url, redirect_count = self._follow_redirects(url)
        except ResolutionNetworkError as exc:
            if self._looks_like_store_url(url):
                # The input was already a real store URL (not an aggregator
                # or shortener); keep it canonical instead of marking the
                # product pending on a transient network failure.
                strategy = self._select_strategy(url)
                cleaned = strategy.canonicalize(url)
                elapsed = (time.monotonic() - start) * 1000
                logger.warning(
                    "Resolution network failure for store URL {} ({}); keeping it canonical",
                    url, exc,
                )
                return ResolutionResult(
                    original_url=url,
                    resolved_url=cleaned,
                    redirect_count=0,
                    elapsed_ms=elapsed,
                    is_canonical=True,
                    reason="kept_canonical",
                    domain=self._hostname(cleaned),
                )
            return self._fail(url, str(exc), start, exc.reason)
        except ResolutionError as exc:
            return self._fail(url, str(exc), start, exc.reason)

        strategy = self._select_strategy(final_url)
        cleaned = strategy.canonicalize(final_url)
        elapsed = (time.monotonic() - start) * 1000

        if self._is_aggregator(cleaned):
            logger.warning(
                "URL {} resolved to aggregator domain '{}'; rejected",
                url, self._hostname(cleaned),
            )
            return ResolutionResult(
                original_url=url,
                resolved_url=cleaned,
                redirect_count=redirect_count,
                elapsed_ms=elapsed,
                is_canonical=False,
                error=f"resolved to aggregator domain '{self._hostname(cleaned)}'",
                reason="aggregator",
                domain=self._hostname(cleaned),
            )

        logger.info(
            "Canonical URL resolved: {} -> {} ({} redirects, {:.0f} ms)",
            url, cleaned, redirect_count, elapsed,
        )
        return ResolutionResult(
            original_url=url,
            resolved_url=cleaned,
            redirect_count=redirect_count,
            elapsed_ms=elapsed,
            is_canonical=True,
            reason="ok",
            domain=self._hostname(cleaned),
        )

    def _follow_redirects(self, url: str) -> tuple[str, int]:
        """Follow the redirect chain and return ``(final_url, hops)``."""
        current = url
        visited: set[str] = set()
        hops = 0

        while hops <= self._max_redirects:
            if current in visited:
                raise ResolutionRedirectLoop("redirect loop detected")
            visited.add(current)

            response = self._request(current)

            if response.status_code in _REDIRECT_STATUS_CODES:
                location = response.headers.get("Location", "")
                if not location:
                    return current, hops
                current = urljoin(current, location)
                hops += 1
                continue

            return response.url or current, hops

        raise ResolutionTooManyRedirects(f"exceeded maximum redirects ({self._max_redirects})")

    def _request(self, url: str) -> requests.Response:
        """Perform a HEAD request (GET fallback), retrying on network errors.

        Transient failures (timeout/connection) are retried with exponential
        backoff before the resolution is given up on.
        """
        last_error: ResolutionNetworkError | None = None

        for attempt in range(self._max_retries + 1):
            try:
                response = self._session.head(url, timeout=self._timeout, allow_redirects=False)
                if response.status_code in _HEAD_UNSUPPORTED_STATUS_CODES:
                    response = self._session.get(url, timeout=self._timeout, allow_redirects=False)
                return response
            except requests.exceptions.Timeout as exc:
                last_error = ResolutionTimeout(f"request timed out: {exc}")
            except requests.exceptions.ConnectionError as exc:
                last_error = ResolutionConnectionError(f"connection error: {exc}")
            except requests.exceptions.RequestException as exc:
                raise ResolutionError(f"request failed: {exc}") from exc

            if attempt < self._max_retries:
                delay = self._retry_backoff * (2**attempt)
                if delay > 0:
                    time.sleep(delay)

        assert last_error is not None
        raise last_error

    # ------------------------------------------------------------------
    # Cache
    # ------------------------------------------------------------------

    def _cache_get(self, key: str) -> ResolutionResult | None:
        if self._cache_ttl <= 0:
            return None
        entry = self._cache.get(key)
        if entry is None:
            return None
        expires_at, result = entry
        if time.monotonic() > expires_at:
            self._cache.pop(key, None)
            return None
        return result

    def _cache_put(self, key: str, result: ResolutionResult) -> None:
        if self._cache_ttl <= 0:
            return
        if len(self._cache) >= self._max_cache_size:
            self._evict_expired()
            if len(self._cache) >= self._max_cache_size:
                self._cache.pop(next(iter(self._cache)))
        self._cache[key] = (time.monotonic() + self._cache_ttl, result)

    def _evict_expired(self) -> None:
        now = time.monotonic()
        expired = [k for k, (expires_at, _) in self._cache.items() if now > expires_at]
        for key in expired:
            self._cache.pop(key, None)

    # ------------------------------------------------------------------
    # Strategy selection
    # ------------------------------------------------------------------

    def _select_strategy(self, url: str) -> BaseResolutionStrategy:
        for strategy in self._strategies:
            if strategy.matches(url):
                return strategy
        return self._generic_strategy

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _hostname(self, url: str) -> str:
        host = (urlparse(url).hostname or "").lower()
        return host[4:] if host.startswith("www.") else host

    def _is_aggregator(self, url: str) -> bool:
        return self._hostname(url) in AGGREGATOR_DOMAINS

    def _is_shortener(self, url: str) -> bool:
        return self._hostname(url) in SHORTENER_DOMAINS

    def _looks_like_store_url(self, url: str) -> bool:
        host = self._hostname(url)
        return bool(host) and not self._is_aggregator(url) and not self._is_shortener(url)

    def _fail(self, url: str, message: str, start: float, reason: str) -> ResolutionResult:
        elapsed = (time.monotonic() - start) * 1000
        logger.error("Canonical resolution failed for {}: {}", url, message)
        return ResolutionResult(
            original_url=url,
            resolved_url="",
            redirect_count=0,
            elapsed_ms=elapsed,
            is_canonical=False,
            error=message,
            reason=reason,
        )
