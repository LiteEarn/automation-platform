"""Price validator.

Evaluates the promotion price data: the current price must be positive,
the original price (when present) must not be lower than the current one,
and the discount must not exceed 95%. Requires a promotion to evaluate.
"""

from __future__ import annotations

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator

_KNOWN_CURRENCIES: frozenset[str] = frozenset({"BRL", "USD", "EUR", "ARS", "MXN", "CLP", "PEN", "COP"})


class PriceValidator(QualityValidator):
    """Evaluates promotion price consistency."""

    name = "price"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        if promotion is None:
            return self._result(
                0,
                "Price validation not applicable: no promotion data",
                applicable=False,
            )

        current = promotion.current_price
        original = promotion.original_price

        if current is None or current <= 0:
            return self._result(
                0,
                "Current price is missing or not positive",
                metadata={"current_price": current},
            )

        if original is not None and original < current:
            return self._result(
                40,
                "Original price is lower than the current price",
                metadata={"current_price": current, "original_price": original},
            )

        discount = promotion.discount_percentage
        if discount is not None and discount < 0:
            return self._result(
                40,
                "Discount percentage is negative",
                metadata={"discount_percentage": discount},
            )
        if discount is not None and discount > 95:
            return self._result(
                40,
                "Discount percentage exceeds 95%",
                metadata={"discount_percentage": discount},
            )

        warnings: list[str] = []
        currency = (promotion.currency or "").strip().upper()
        if not currency:
            warnings.append("Promotion has no currency set")
        elif currency not in _KNOWN_CURRENCIES:
            warnings.append(f"Currency '{currency}' is not a known code")

        if warnings:
            return self._result(90, "Price data is acceptable with warnings", warnings=warnings)

        return self._result(100, "Price data is valid")
