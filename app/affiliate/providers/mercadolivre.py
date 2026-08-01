"""Mercado Livre affiliate provider.

Generates affiliate links for Mercado Livre products using the
Mercado Livre Affiliate program. Requires an affiliate ID.
"""

from __future__ import annotations

from loguru import logger

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.providers.base import AffiliateProvider
from app.domain.entities.product import Product


class MercadoLivreProvider(AffiliateProvider):
    """Mercado Livre affiliate link generator.

    Generates links by appending affiliate tracking parameters.
    """

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        configuration: dict | None = None,
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._config = configuration or {}

    @property
    def provider_name(self) -> str:
        return "mercadolivre"

    def generate_link(
        self,
        product: Product,
        campaign: str = "",
        sub_id: str = "",
    ) -> AffiliateLink:
        """Generate a Mercado Livre affiliate link.

        Appends the affiliate ID and tracking parameters to the product URL.
        """
        affiliate_id = self._config.get("affiliate_id", self._api_key)

        if not product.product_url:
            logger.warning("Mercado Livre: empty product URL for product {}", product.id)
            return AffiliateLink(
                product_id=product.id or 0,
                provider=self.provider_name,
                original_url="",
                affiliate_url="",
                campaign=campaign,
                sub_id=sub_id,
                status=LinkStatus.INACTIVE,
            )

        separator = "&" if "?" in product.product_url else "?"
        affiliate_url = f"{product.product_url}{separator}matt_tool={affiliate_id}"

        if campaign:
            affiliate_url += f"&matt_word={campaign}"
        if sub_id:
            affiliate_url += f"&matt_source={sub_id}"

        return AffiliateLink(
            product_id=product.id or 0,
            provider=self.provider_name,
            original_url=product.product_url,
            affiliate_url=affiliate_url,
            campaign=campaign,
            sub_id=sub_id,
            metadata={"affiliate_id": affiliate_id},
            status=LinkStatus.ACTIVE,
        )

    def validate_credentials(self) -> bool:
        """Validate Mercado Livre credentials."""
        return bool(self._api_key or self._config.get("affiliate_id"))

    def health(self) -> dict:
        """Return Mercado Livre provider health."""
        return {
            "provider": self.provider_name,
            "reachable": True,
            "credentials_valid": self.validate_credentials(),
            "configured": bool(self._api_key or self._config),
        }
