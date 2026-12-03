"""Quality validator base class.

Every validator is a self-contained, side-effect free check following the
**Strategy pattern**: the :class:`QualityEngine` treats validators as a
list of interchangeable checks, each identified by a stable ``name`` that
is used to look up its weight in the scoring configuration.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult


class QualityValidator(ABC):
    """Abstract quality check.

    Validators must be independent of each other and must not perform
    side effects (no link generation, publishing, filtering or deletion).
    """

    name: str = "base"
    pass_threshold: float = 50.0

    @abstractmethod
    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        """Evaluate ``product`` (and optionally ``promotion``) quality.

        Args:
            product: The product being validated.
            promotion: Optional associated promotion.

        Returns:
            A :class:`ValidationResult` with a 0–100 score.
        """

    def _result(
        self,
        score: float,
        message: str = "",
        warnings: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        applicable: bool = True,
    ) -> ValidationResult:
        """Build a result, clamping the score and deriving ``passed``."""
        clamped = min(100.0, max(0.0, float(score)))
        return ValidationResult(
            validator=self.name,
            score=round(clamped, 2),
            passed=clamped >= self.pass_threshold and applicable,
            message=message,
            warnings=list(warnings or []),
            metadata=dict(metadata or {}),
            applicable=applicable,
        )
