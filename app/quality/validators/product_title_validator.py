"""Product title validator.

Scores the title on presence, length, HTML content, placeholder text and
spacing. Short or placeholder-looking titles are issues; very long titles
and minor formatting problems are warnings.
"""

from __future__ import annotations

import re

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator

_MIN_LENGTH = 10
_MAX_LENGTH = 120

# Common placeholder/garbage words that should never appear in a title.
_PLACEHOLDER_WORDS: frozenset[str] = frozenset(
    {
        "lorem",
        "ipsum",
        "placeholder",
        "exemplo",
        "produto-teste",
        "produto teste",
        "test-product",
        "teste",
        "sample",
        "dummy",
        "sem título",
        "sem titulo",
    }
)

_HTML_TAG = re.compile(r"<[^>]+>")
_DUPLICATED_SPACES = re.compile(r"\s{2,}")


class ProductTitleValidator(QualityValidator):
    """Evaluates product title quality."""

    name = "product_title"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        title = (product.title or "").strip()

        if not title:
            return self._result(0, "Product title is empty")

        if _HTML_TAG.search(title):
            return self._result(
                0,
                "Product title contains HTML markup",
                metadata={"title": title},
            )

        warnings: list[str] = []
        length = len(title)

        if length < _MIN_LENGTH:
            return self._result(
                40,
                f"Product title is too short ({length} characters)",
                metadata={"title": title, "length": length},
            )

        if length > _MAX_LENGTH:
            warnings.append(f"Product title exceeds {_MAX_LENGTH} characters")

        if _DUPLICATED_SPACES.search(title):
            warnings.append("Product title contains duplicated spaces")

        lowered = title.lower()
        if any(word in lowered for word in _PLACEHOLDER_WORDS):
            warnings.append("Product title looks like placeholder text")

        if warnings:
            return self._result(90, "Product title is acceptable with warnings", warnings=warnings)

        return self._result(100, "Product title is valid")
