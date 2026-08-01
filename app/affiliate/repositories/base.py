"""Abstract repository interfaces for the affiliate module.

Following the Dependency Inversion Principle, higher layers depend on
these abstractions while lower layers provide concrete implementations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from app.affiliate.models.affiliate_link import AffiliateLink
from app.affiliate.models.affiliate_program import AffiliateProgram


class AffiliateProgramRepository(ABC):
    """Interface for affiliate program persistence."""

    @abstractmethod
    def find_by_provider(self, provider: str) -> Optional[AffiliateProgram]:
        """Find a program by provider name."""

    @abstractmethod
    def find_enabled(self) -> list[AffiliateProgram]:
        """Return all enabled programs."""

    @abstractmethod
    def save(self, program: AffiliateProgram) -> AffiliateProgram:
        """Persist a new program."""

    @abstractmethod
    def update(self, program: AffiliateProgram) -> AffiliateProgram:
        """Update an existing program."""

    @abstractmethod
    def find_all(self) -> list[AffiliateProgram]:
        """Return all programs."""


class AffiliateLinkRepository(ABC):
    """Interface for affiliate link persistence."""

    @abstractmethod
    def save(self, link: AffiliateLink) -> AffiliateLink:
        """Persist a new affiliate link."""

    @abstractmethod
    def update(self, link: AffiliateLink) -> AffiliateLink:
        """Update an existing affiliate link."""

    @abstractmethod
    def find_by_product(self, product_id: int) -> list[AffiliateLink]:
        """Find all affiliate links for a product."""

    @abstractmethod
    def find_by_provider(self, provider: str) -> list[AffiliateLink]:
        """Find all affiliate links for a provider."""

    @abstractmethod
    def exists(self, product_id: int, provider: str, campaign: str = "") -> bool:
        """Check if an affiliate link already exists."""

    @abstractmethod
    def find_one(self, product_id: int, provider: str, campaign: str = "") -> Optional[AffiliateLink]:
        """Find a specific affiliate link."""

    @abstractmethod
    def find_all(self) -> list[AffiliateLink]:
        """Return all affiliate links."""

    @abstractmethod
    def count(self) -> int:
        """Count total affiliate links."""

    @abstractmethod
    def count_by_provider(self) -> dict[str, int]:
        """Count links grouped by provider."""

    @abstractmethod
    def find_product_ids_with_link(self, provider: str) -> set[int]:
        """Return product IDs that already have a link for the given provider."""

    @abstractmethod
    def find_product_ids_with_any_link(self) -> set[int]:
        """Return product IDs that have at least one affiliate link."""

    @abstractmethod
    def delete_by_product(self, product_id: int) -> int:
        """Delete all affiliate links for a product. Returns count deleted."""
