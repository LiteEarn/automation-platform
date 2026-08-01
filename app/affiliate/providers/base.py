"""Abstract base provider for affiliate link generation.

All affiliate providers must implement this interface.
The provider must know NOTHING about collectors, AI, media, or publishers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.affiliate.models.affiliate_link import AffiliateLink
from app.domain.entities.product import Product


class AffiliateProvider(ABC):
    """Abstract base class for affiliate link providers.

    Each provider knows how to:
    - Generate an affiliate link from a Product
    - Validate its own credentials
    - Report its health status
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique identifier for this provider (e.g. 'amazon', 'shopee')."""

    @abstractmethod
    def generate_link(
        self,
        product: Product,
        campaign: str = "",
        sub_id: str = "",
    ) -> AffiliateLink:
        """Generate an affiliate link for a product.

        Args:
            product: The product to create an affiliate link for.
            campaign: Optional campaign identifier for tracking.
            sub_id: Optional sub-tracking identifier.

        Returns:
            An AffiliateLink with the generated affiliate URL.
        """

    @abstractmethod
    def validate_credentials(self) -> bool:
        """Validate that the provider credentials are configured and valid.

        Returns:
            True if credentials are valid and the provider can operate.
        """

    @abstractmethod
    def health(self) -> dict:
        """Return health status of this provider.

        Returns:
            Dict with status information (reachable, latency, etc.).
        """
