"""Weighted scoring engine.

Combines individual validator scores into a single 0–100 overall score.
Weights are configurable and are applied to the validators that are
applicable; the total is renormalised so that the maximum possible score
remains 100 even when some checks are not applicable (e.g. no promotion).
"""

from __future__ import annotations

from loguru import logger

from app.quality.domain.validation import ValidationResult

# Default weights for the nine built-in validators. They sum to 100.
DEFAULT_WEIGHTS: dict[str, float] = {
    "canonical_url": 20.0,
    "product_title": 15.0,
    "price": 15.0,
    "image": 10.0,
    "store": 10.0,
    "category": 5.0,
    "promotion": 10.0,
    "duplicate": 10.0,
    "affiliate_eligibility": 5.0,
}


class ScoringEngine:
    """Weighted aggregation of :class:`ValidationResult` scores."""

    def __init__(self, weights: dict[str, float] | None = None) -> None:
        self._weights = dict(DEFAULT_WEIGHTS if weights is None else weights)
        if not self._weights:
            raise ValueError("ScoringEngine requires at least one weight")
        for name, weight in self._weights.items():
            if weight < 0:
                raise ValueError(f"Weight for '{name}' must be non-negative")

    @property
    def weights(self) -> dict[str, float]:
        """Return a copy of the configured weights."""
        return dict(self._weights)

    def score(self, results: list[ValidationResult]) -> float:
        """Compute the weighted overall score for ``results``.

        Non-applicable results are excluded and the denominator is
        renormalised so the maximum remains 100.
        """
        applicable = [r for r in results if r.applicable]
        if not applicable:
            return 0.0

        total_weight = 0.0
        weighted_sum = 0.0
        missing_weights: set[str] = set()

        for result in applicable:
            weight = self._weights.get(result.validator, 1.0)
            if result.validator not in self._weights:
                missing_weights.add(result.validator)
            total_weight += weight
            weighted_sum += weight * result.score

        if missing_weights:
            logger.warning(
                "ScoringEngine: validators without a configured weight: {}",
                ", ".join(sorted(missing_weights)),
            )

        if total_weight <= 0:
            return 0.0

        return round(weighted_sum / total_weight, 2)
