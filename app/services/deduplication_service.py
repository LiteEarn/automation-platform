"""Deduplication service.

Determines whether a product or promotion already exists in the
database.  Uses the repository layer for lookups.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from loguru import logger

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.domain.repositories.base import ProductRepository, PromotionRepository


class DeduplicationResult:
    """Result of a deduplication check."""

    def __init__(self) -> None:
        """Initialize the deduplication result."""
        self.new_products: int = 0
        self.existing_products: int = 0
        self.new_promotions: int = 0
        self.duplicate_promotions: int = 0

    @property
    def total_processed(self) -> int:
        """Total items processed."""
        return self.new_products + self.existing_products

    def __repr__(self) -> str:
        return (
            f"DeduplicationResult(new_products={self.new_products}, "
            f"existing_products={self.existing_products}, "
            f"new_promotions={self.new_promotions}, "
            f"duplicate_promotions={self.duplicate_promotions})"
        )


class DeduplicationService:
    """Stateless service that prevents duplicate products and promotions.

    Parameters
    ----------
    product_repo:
        Repository for product lookups.
    promotion_repo:
        Repository for promotion lookups.
    """

    def __init__(
        self,
        product_repo: ProductRepository,
        promotion_repo: PromotionRepository,
    ) -> None:
        self._product_repo = product_repo
        self._promotion_repo = promotion_repo
        self._result = DeduplicationResult()

    def find_existing_product(self, product: Product) -> Optional[Product]:
        """Return an existing product that matches by hash or URL.

        Parameters
        ----------
        product:
            The normalised product to check.

        Returns
        -------
        Product or None
            The persisted product if a duplicate was found.
        """
        existing = self._product_repo.find_by_hash(product.hash)
        if existing is not None:
            return existing

        if not product.product_url:
            return None

        existing = self._product_repo.find_by_url(product.product_url)
        return existing

    def resolve_product(self, product: Product) -> Product:
        """Check if a product already exists and return the persisted version.

        If the product does not exist, it is saved and the new entity is returned.
        If it already exists, the existing entity is returned.

        Args:
            product: The normalized Product to check.

        Returns:
            The persisted Product (either new or existing).
        """
        existing = self.find_existing_product(product)
        if existing is not None:
            self._result.existing_products += 1
            logger.debug("Product already exists: {}", product.title[:50])
            return existing

        saved = self._product_repo.save(product)
        self._result.new_products += 1
        logger.debug("New product created: {}", product.title[:50])
        return saved

    def is_promotion_duplicate(self, promotion: Promotion) -> bool:
        """Check if a promotion with the same hash already exists.

        Parameters
        ----------
        promotion:
            The normalised promotion to check (must have ``hash`` set).
        """
        if not promotion.hash:
            return False
        exists = self._promotion_repo.exists(promotion.hash)
        if exists:
            self._result.duplicate_promotions += 1
        return exists

    def is_duplicate_promotion(self, promotion: Promotion) -> bool:
        """Alias for is_promotion_duplicate."""
        return self.is_promotion_duplicate(promotion)

    def save_promotion(self, promotion: Promotion) -> Promotion:
        """Save a promotion that has been verified as non-duplicate.

        Args:
            promotion: The Promotion to save.

        Returns:
            The saved Promotion.
        """
        saved = self._promotion_repo.save(promotion)
        self._result.new_promotions += 1
        return saved

    def filter_new_products(
        self, products: List[Product]
    ) -> Tuple[List[Product], int, int]:
        """Separate new products from existing ones.

        Returns
        -------
        tuple[list[Product], int, int]
            (new_products, new_count, existing_count)
        """
        new_products: List[Product] = []
        existing_count = 0

        for product in products:
            existing = self.find_existing_product(product)
            if existing is None:
                new_products.append(product)
            else:
                existing_count += 1

        return new_products, len(new_products), existing_count

    def filter_new_promotions(
        self, promotions: List[Promotion]
    ) -> Tuple[List[Promotion], int, int]:
        """Separate new promotions from duplicates.

        Returns
        -------
        tuple[list[Promotion], int, int]
            (new_promotions, new_count, duplicate_count)
        """
        new_promotions: List[Promotion] = []
        duplicate_count = 0

        for promo in promotions:
            if self.is_promotion_duplicate(promo):
                duplicate_count += 1
            else:
                new_promotions.append(promo)

        return new_promotions, len(new_promotions), duplicate_count

    def get_result(self) -> DeduplicationResult:
        """Get the current deduplication statistics.

        Returns:
            A DeduplicationResult with counts.
        """
        return self._result

    def reset_counters(self) -> None:
        """Reset all deduplication counters."""
        self._result = DeduplicationResult()
