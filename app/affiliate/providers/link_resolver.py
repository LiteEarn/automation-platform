"""Short URL resolution.

Resolves short URLs (amzn.to, meli.la, s.shopee.com.br, etc.)
to their final destination URLs.
"""

from __future__ import annotations

from urllib.parse import urlparse

import requests
from loguru import logger


class LinkResolver:
    """Resolves short/redirect URLs to their final destination.

    Uses HTTP HEAD requests with redirect following to resolve
    shortened affiliate URLs without downloading the full page.
    """

    DEFAULT_TIMEOUT = 10
    MAX_REDIRECTS = 5

    SHORT_URL_DOMAINS: set[str] = {
        "amzn.to",
        "a.co",
        "amzn.in",
        "meli.la",
        "s.shopee.com.br",
        "s.shopee.com.sg",
        "s.shopee.co.th",
        "s.shopee.vn",
        "s.shopee.my",
        "s.shopee.ph",
        "s.shopee.id",
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "is.gd",
    }

    def __init__(self, timeout: int = DEFAULT_TIMEOUT) -> None:
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
        })

    def resolve(self, url: str) -> str:
        """Resolve a short URL to its final destination.

        Args:
            url: The URL to resolve (may be a short URL).

        Returns:
            The final resolved URL. Returns the original URL if
            resolution fails or if it's not a short URL.
        """
        if not url:
            return url

        if not self.is_short_url(url):
            return url

        return self._follow_redirects(url)

    def is_short_url(self, url: str) -> bool:
        """Check if a URL is a known short URL."""
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        return host in self.SHORT_URL_DOMAINS

    def _follow_redirects(self, url: str) -> str:
        """Follow HTTP redirects to resolve the final URL."""
        current = url
        visited: set[str] = set()

        for _ in range(self.MAX_REDIRECTS):
            if current in visited:
                logger.warning("LinkResolver: redirect loop detected for {}", url)
                return current
            visited.add(current)

            try:
                response = self._session.head(
                    current,
                    timeout=self._timeout,
                    allow_redirects=False,
                )

                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location", "")
                    if not location:
                        return current
                    if location.startswith("/"):
                        parsed = urlparse(current)
                        location = f"{parsed.scheme}://{parsed.netloc}{location}"
                    current = location
                else:
                    return current

            except requests.RequestException as exc:
                logger.warning("LinkResolver: failed to resolve {}: {}", current, exc)
                return current

        logger.warning("LinkResolver: max redirects ({}) exceeded for {}", self.MAX_REDIRECTS, url)
        return current
