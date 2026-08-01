"""Quality validation result.

A :class:`ValidationResult` is produced by a single validator for a single
product (and optionally promotion). Scores are always expressed on a 0–100
scale, where 100 means the check passed cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ValidationResult:
    """Outcome of one quality check.

    Attributes:
        validator: Name of the validator that produced this result. Matches
            the key used for weights in :class:`ScoringEngine`.
        score: Score between 0 and 100.
        passed: Whether the check passed (score above the validator's
            threshold). Non-applicable checks are considered passed.
        message: Human-readable summary of the outcome.
        warnings: Non-critical observations (do not fail the check).
        metadata: Arbitrary extra data produced by the validator.
        applicable: False when the check could not be performed (for
            example a promotion-dependent check with no promotion). Such
            results are excluded from the weighted score.
    """

    validator: str
    score: float
    passed: bool
    message: str = ""
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    applicable: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly dictionary representation."""
        return {
            "validator": self.validator,
            "score": round(self.score, 2),
            "passed": self.passed,
            "message": self.message,
            "warnings": list(self.warnings),
            "metadata": dict(self.metadata),
            "applicable": self.applicable,
        }
