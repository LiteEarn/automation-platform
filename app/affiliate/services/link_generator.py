"""AffiliateLinkGenerator — resolve the monetized link for a product.

Picks the best available affiliate URL for a product so publishers (e.g. the
Telegram publisher) can point clicks at an affiliate link instead of a bare
deal URL, generating commission on every conversion (Story-006).
"""

from __future__ import annotations

from loguru import logger

from app.affiliate.models.affiliate_link import LinkStatus
from app.affiliate.services.affiliate_service import AffiliateService
from app.domain.entities.product import Product


class AffiliateLinkGenerator:
    """Resolve (find or generate) the affiliate URL for a product."""

    def __init__(
        self,
        affiliate_service: AffiliateService,
        campaign: str = "",
        generate_if_missing: bool = True,
    ) -> None:
        self._service = affiliate_service
        self._campaign = campaign
        self._generate_if_missing = generate_if_missing

    def resolve_affiliate_url(
        self,
        product: Product,
        providers: list[str] | None = None,
    ) -> str:
        """Return the best affiliate URL for *product*, or ``""`` when none.

        Prefers an existing active link, then any stored link, then generates
        a new one when ``generate_if_missing`` is enabled. A generation
        failure is logged and never raised, so callers (publishers) always
        receive a string.
        """
        if product.id is None or not product.store_url:
            return ""

        existing = self._service.get_links_for_product(product.id)
        for link in existing:
            if link.status == LinkStatus.ACTIVE and link.affiliate_url:
                return link.affiliate_url
        for link in existing:
            if link.affiliate_url:
                return link.affiliate_url

        if not self._generate_if_missing:
            return ""

        try:
            links = self._service.generate_for_product(
                product.id,
                product,
                providers=providers,
                campaign=self._campaign,
            )
        except Exception as exc:  # noqa: BLE001 - never block the publisher
            logger.error("Affiliate link generation failed for product {}: {}", product.id, exc)
            return ""

        for link in links:
            if link.affiliate_url:
                return link.affiliate_url
        return ""
