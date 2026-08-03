"""Category validator.

Checks that the product category is present and specific enough. Generic
placeholder categories are warnings; a missing or overly short category is
an issue.
"""

from __future__ import annotations

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator

_GENERIC_CATEGORIES: frozenset[str] = frozenset(
    {
        "outros",
        "outros produtos",
        "geral",
        "variados",
        "miscelânea",
        "miscelanea",
        "diversos",
        "todas as categorias",
        "n/a",
        "na",
    }
)

_MIN_CATEGORY_LENGTH = 3


class CategoryValidator(QualityValidator):
    """Evaluates product category quality."""

    name = "category"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        category = (product.category or "").strip()

        if not category:
            return self._result(0, "Product category is missing")

        lowered = category.lower()
        if lowered in _GENERIC_CATEGORIES:
            return self._result(
                60,
                "Product category is generic",
                warnings=[f"Generic category: {category}"],
            )

        if len(category) < _MIN_CATEGORY_LENGTH:
            return self._result(
                40,
                "Product category is too short to be meaningful",
                metadata={"category": category},
            )

        return self._result(100, f"Category '{category}' is meaningful")
