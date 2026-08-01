"""Amazon affiliate provider.

Generates affiliate links for Amazon products using the Amazon Associates
program. Requires an API key and tracking tag to be configured.
"""

from __future__ import annotations

from urllib.parse import urlencode, quote

from loguru import logger

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.providers.base import AffiliateProvider
from app.domain.entities.product import Product


class AmazonProvider(AffiliateProvider):
    """Amazon Associates affiliate link generator.

    Generates links in the format:
    https://www.amazon.com.br/dp/{ASIN}?tag={TAG}&linkCode=ogi
    """

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        access_token: str = "",
        configuration: dict | None = None,
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._access_token = access_token
        self._config = configuration or {}

    @property
    def provider_name(self) -> str:
        return "amazon"

    def generate_link(
        self,
        product: Product,
        campaign: str = "",
        sub_id: str = "",
    ) -> AffiliateLink:
        """Generate an Amazon affiliate link.

        Extracts the ASIN from the product URL and appends the tracking tag.
        """
        asin = self._extract_asin(product.product_url)
        tracking_tag = self._config.get("tracking_tag", self._api_key)

        if not asin:
            logger.warning("Amazon: could not extract ASIN from URL: {}", product.product_url)
            affiliate_url = self._build_generic_link(product.product_url, tracking_tag)
        else:
            affiliate_url = self._build_asin_link(asin, tracking_tag)

        params = {}
        if campaign:
            params["tag"] = f"{tracking_tag}-{campaign}"
            affiliate_url = self._build_asin_link(asin, f"{tracking_tag}-{campaign}") if asin else self._build_generic_link(product.product_url, f"{tracking_tag}-{campaign}")
        if sub_id:
            params["linkCode"] = sub_id

        return AffiliateLink(
            product_id=product.id or 0,
            provider=self.provider_name,
            original_url=product.product_url,
            affiliate_url=affiliate_url,
            campaign=campaign,
            sub_id=sub_id,
            metadata={"asin": asin, "tracking_tag": tracking_tag},
            status=LinkStatus.ACTIVE,
        )

    def validate_credentials(self) -> bool:
        """Validate Amazon credentials."""
        return bool(self._api_key or self._config.get("tracking_tag"))

    def health(self) -> dict:
        """Return Amazon provider health."""
        return {
            "provider": self.provider_name,
            "reachable": True,
            "credentials_valid": self.validate_credentials(),
            "configured": bool(self._api_key or self._config),
        }

    @staticmethod
    def _extract_asin(url: str) -> str:
        """Extract ASIN from an Amazon URL."""
        import re
        patterns = [
            r"/dp/([A-Z0-9]{10})",
            r"/gp/product/([A-Z0-9]{10})",
            r"/ASIN/([A-Z0-9]{10})",
            r"/product/([A-Z0-9]{10})",
        ]
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return ""

    def _build_asin_link(self, asin: str, tag: str) -> str:
        """Build an Amazon affiliate link from an ASIN."""
        params = {"tag": tag, "linkCode": "ogi"}
        return f"https://www.amazon.com.br/dp/{asin}?{urlencode(params)}"

    def _build_generic_link(self, url: str, tag: str) -> str:
        """Build a generic Amazon affiliate link."""
        sep = "&" if "?" in url else "?"
        return f"{url}{sep}tag={quote(tag)}"
