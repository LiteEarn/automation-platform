"""Canonical URL resolution service.

Resolves deal-aggregator, shortened and redirect URLs to the canonical
store URL **before** a product is persisted.

The service is deliberately decoupled from collectors: it only receives a
URL and returns a :class:`ResolutionResult`. It can be reused anywhere
(collection pipeline, affiliate engine, validation, etc.).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import requests
from loguru import logger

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


@dataclass
class ResolutionResult:
    """Outcome of a canonical URL resolution attempt."""

    original_url: str
    resolved_url: str
    redirect_count: int
    elapsed_ms: float
    is_canonical: bool
    error: str = ""
    domain: str = ""

    @property
    def ok(self) -> bool:
        """True when the URL was resolved to a canonical store URL."""
        return self.is_canonical and not self.error


class ResolutionError(Exception):
    """Raised when a URL cannot be resolved to a canonical store URL."""


class ResolutionNetworkError(ResolutionError):
    """Raised on transient network failures (timeout, connection error)."""


class CanonicalUrlResolver:
    """Resolve a URL to its canonical store form.

    Steps:
    1. Validate that the input is an absolute HTTP(S) URL.
    2. Follow redirects (301/302/303/307/308) manually so the number of
       hops can be tracked and loops/timeouts reported.
    3. Clean the final URL (drop tracking params and fragments).
    4. Reject URLs whose final destination is still a deal aggregator.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        max_redirects: int = 5,
        session: requests.Session | None = None,
    ) -> None:
        self._timeout = timeout
        self._max_redirects = max_redirects
        self._session = session or requests.Session()
        self._session.headers.update(_HEADERS)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def resolve(self, url: str) -> ResolutionResult:
        """Resolve ``url`` to its canonical store form.

        Returns a :class:`ResolutionResult`; never raises for expected
        failures (invalid URL, timeout, aggregator destination, etc.).
        """
        start = time.monotonic()

        if not url or not url.strip():
            return self._fail(url, "URL is empty", start)

        url = url.strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return self._fail(url, "URL is not an absolute http(s) URL", start)

        try:
            final_url, redirect_count = self._follow_redirects(url)
        except ResolutionNetworkError as exc:
            if self._looks_like_store_url(url):
                # The input was already a real store URL (not an aggregator
                # or shortener); keep it canonical instead of marking the
                # product pending on a transient network failure.
                cleaned = self._clean_url(url)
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
                    domain=self._hostname(cleaned),
                )
            return self._fail(url, str(exc), start)
        except ResolutionError as exc:
            return self._fail(url, str(exc), start)

        cleaned = self._clean_url(final_url)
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
            domain=self._hostname(cleaned),
        )

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _follow_redirects(self, url: str) -> tuple[str, int]:
        """Follow the redirect chain and return ``(final_url, hops)``."""
        current = url
        visited: set[str] = set()
        hops = 0

        while hops <= self._max_redirects:
            if current in visited:
                raise ResolutionError("redirect loop detected")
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

        raise ResolutionError(f"exceeded maximum redirects ({self._max_redirects})")

    def _request(self, url: str) -> requests.Response:
        """Perform a HEAD request, falling back to GET when rejected."""
        try:
            response = self._session.head(url, timeout=self._timeout, allow_redirects=False)
        except requests.exceptions.Timeout as exc:
            raise ResolutionNetworkError(f"request timed out: {exc}") from exc
        except requests.exceptions.ConnectionError as exc:
            raise ResolutionNetworkError(f"connection error: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            raise ResolutionError(f"request failed: {exc}") from exc

        if response.status_code in _HEAD_UNSUPPORTED_STATUS_CODES:
            try:
                response = self._session.get(url, timeout=self._timeout, allow_redirects=False)
            except requests.exceptions.Timeout as exc:
                raise ResolutionNetworkError(f"request timed out: {exc}") from exc
            except requests.exceptions.ConnectionError as exc:
                raise ResolutionNetworkError(f"connection error: {exc}") from exc
            except requests.exceptions.RequestException as exc:
                raise ResolutionError(f"request failed: {exc}") from exc

        return response

    def _clean_url(self, url: str) -> str:
        """Return the URL with tracking params and fragments removed."""
        parsed = urlparse(url)
        scheme = parsed.scheme.lower() or "https"
        netloc = (parsed.netloc or "").lower()

        if scheme == "http" and netloc.endswith(":80"):
            netloc = netloc[:-3]
        elif scheme == "https" and netloc.endswith(":443"):
            netloc = netloc[:-4]

        pairs = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in _TRACKING_PARAMS
        ]
        query = urlencode(pairs)
        return urlunparse((scheme, netloc, parsed.path or "/", parsed.params, query, ""))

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

    def _fail(self, url: str, message: str, start: float) -> ResolutionResult:
        elapsed = (time.monotonic() - start) * 1000
        logger.error("Canonical resolution failed for {}: {}", url, message)
        return ResolutionResult(
            original_url=url,
            resolved_url="",
            redirect_count=0,
            elapsed_ms=elapsed,
            is_canonical=False,
            error=message,
        )
