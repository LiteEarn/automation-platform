"""Duplicate validator.

Detects duplicate products/promotions using the deterministic hashes.
The duplicate check needs the persistence repositories; when they are not
available the validator degrades to a warning instead of a hard failure.
"""

from __future__ import annotations

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.domain.repositories.base import ProductRepository, PromotionRepository
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator


class DuplicateValidator(QualityValidator):
    """Evaluates whether a product/promotion is a duplicate."""

    name = "duplicate"

    def __init__(
        self,
        product_repo: ProductRepository | None = None,
        promotion_repo: PromotionRepository | None = None,
    ) -> None:
        self._product_repo = product_repo
        self._promotion_repo = promotion_repo

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        if self._product_repo is None and self._promotion_repo is None:
            return self._result(
                90,
                "Duplicate check skipped: no repositories provided",
                warnings=["Duplicate check unavailable"],
            )

        duplicate = self._find_duplicate_product(product)
        if duplicate is not None:
            return self._result(
                0,
                "Duplicate product detected (same hash)",
                metadata={"duplicate_of": duplicate.id},
            )

        if (
            promotion is not None
            and promotion.id is None
            and promotion.hash
            and self._promotion_repo is not None
            and self._promotion_repo.exists(promotion.hash)
        ):
            return self._result(
                0,
                "Duplicate promotion detected (same hash)",
                metadata={"promotion_hash": promotion.hash},
            )

        if not product.hash:
            return self._result(
                80,
                "Product has no hash; duplicate check is unreliable",
                warnings=["Missing product hash"],
            )

        return self._result(100, "No duplicate detected")

    def _find_duplicate_product(self, product: Product) -> Product | None:
        """Return another product sharing the same hash, if any."""
        if self._product_repo is None or not product.hash:
            return None
        existing = self._product_repo.find_by_hash(product.hash)
        if existing is None:
            return None
        if existing.id is not None and product.id is not None and existing.id == product.id:
            return None
        return existing
