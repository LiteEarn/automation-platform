"""PublicationRulesService — evaluate promotions against publication rules.

Only promotions approved by every configured rule may be published
(Story-009). Rules are injected through the constructor so the service stays
deterministic and offline; the values come from ``telegram.rules`` in config.

Available rules:
- **Minimum quality score**: the promotion must be at/above ``min_quality_score``
  (based on the product's latest ``QualityReport``, passed in by the caller).
- **Minimum discount**: ``discount_percentage`` must be at/above the minimum.
- **Allowed stores**: when non-empty, the product store must be listed.
- **Allowed categories**: when non-empty, the product category must be listed.

A rule value of ``0``/empty list disables that rule. When no rule is configured
the decision is always APPROVE, so the publisher behaves as before.
"""

from __future__ import annotations

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.telegram.models.publication_decision import PublicationDecision


class PublicationRejectedError(Exception):
    """Raised when a promotion fails the configured publication rules."""

    def __init__(self, decision: PublicationDecision) -> None:
        self.decision = decision
        super().__init__("; ".join(decision.reasons) or "publication rejected")


class PublicationRulesService:
    """Evaluate promotions against configurable publication rules."""

    def __init__(
        self,
        min_quality_score: float = 0.0,
        min_discount_percentage: float = 0.0,
        allowed_stores: list[str] | None = None,
        allowed_categories: list[str] | None = None,
    ) -> None:
        self._min_quality_score = min_quality_score
        self._min_discount_percentage = min_discount_percentage
        self._allowed_stores = set(allowed_stores or [])
        self._allowed_categories = set(allowed_categories or [])

    @property
    def configured(self) -> bool:
        """True when at least one rule is active."""
        return (
            self._min_quality_score > 0
            or self._min_discount_percentage > 0
            or bool(self._allowed_stores)
            or bool(self._allowed_categories)
        )

    def evaluate(
        self,
        promotion: Promotion,
        product: Product | None = None,
        quality_score: float | None = None,
    ) -> PublicationDecision:
        """Apply every configured rule to a promotion and return the verdict.

        Args:
            promotion: The promotion to publish.
            product: Optional product used for the store/category rules.
            quality_score: The latest product quality score, or ``None``.

        Returns:
            A :class:`PublicationDecision` with the reasons for rejection
            (empty when approved).
        """
        reasons: list[str] = []

        if self._min_quality_score > 0:
            if quality_score is None:
                reasons.append(
                    f"no quality score available (min {self._min_quality_score:g})"
                )
            elif quality_score < self._min_quality_score:
                reasons.append(
                    f"quality score {quality_score:g} below minimum {self._min_quality_score:g}"
                )

        if self._min_discount_percentage > 0:
            discount = promotion.discount_percentage
            if discount is None:
                reasons.append("no discount percentage available")
            elif discount < self._min_discount_percentage:
                reasons.append(
                    f"discount {discount:g}% below minimum {self._min_discount_percentage:g}%"
                )

        if self._allowed_stores:
            store = (product.store if product else "") or ""
            if store not in self._allowed_stores:
                reasons.append(f"store {store!r} not allowed")

        if self._allowed_categories:
            category = (product.category if product else "") or ""
            if category not in self._allowed_categories:
                reasons.append(f"category {category!r} not allowed")

        return PublicationDecision(approved=not reasons, reasons=reasons)

    def approve(
        self,
        promotion: Promotion,
        product: Product | None = None,
        quality_score: float | None = None,
    ) -> None:
        """Evaluate a promotion and raise ``PublicationRejectedError`` if denied."""
        decision = self.evaluate(promotion, product=product, quality_score=quality_score)
        if not decision.approved:
            raise PublicationRejectedError(decision)