"""Quality report entity.

Aggregates the outcome of validating a single product (and optionally the
promotion associated with it) into a persisted report.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from app.quality.domain.validation import ValidationResult


class QualityStatus(str, Enum):
    """Overall quality classification of a report."""

    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    INVALID = "invalid"

    @classmethod
    def from_score(cls, score: float) -> "QualityStatus":
        """Map an overall score (0–100) to a quality status."""
        if score >= 90.0:
            return cls.EXCELLENT
        if score >= 75.0:
            return cls.GOOD
        if score >= 60.0:
            return cls.FAIR
        if score >= 40.0:
            return cls.POOR
        return cls.INVALID


class QualityReport(BaseModel):
    """Domain entity representing a persisted quality evaluation."""

    id: int | None = Field(default=None, description="Database primary key")
    product_id: int | None = Field(default=None, description="Validated product id")
    promotion_id: int | None = Field(default=None, description="Associated promotion id")
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0, description="Weighted score (0-100)")
    status: QualityStatus = Field(default=QualityStatus.INVALID)
    issues: list[str] = Field(default_factory=list, description="Failed checks")
    warnings: list[str] = Field(default_factory=list, description="Non-critical observations")
    minimum_score: float = Field(default=70.0, description="Minimum score for the report to pass")
    engine_version: str = Field(default="1.0.0", description="Quality engine version that produced this report")
    validated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    checks: list[ValidationResult] = Field(default_factory=list, description="Per-validator results")

    model_config = {"from_attributes": True}

    @property
    def passes(self) -> bool:
        """True when the overall score meets the configured minimum."""
        return self.overall_score >= self.minimum_score

    def to_dict(self) -> dict:
        """Return a JSON-friendly dictionary representation."""
        return {
            "id": self.id,
            "product_id": self.product_id,
            "promotion_id": self.promotion_id,
            "overall_score": round(self.overall_score, 2),
            "status": self.status.value,
            "issues": list(self.issues),
            "warnings": list(self.warnings),
            "minimum_score": self.minimum_score,
            "engine_version": self.engine_version,
            "validated_at": self.validated_at.isoformat() if self.validated_at else None,
            "passes": self.passes,
        }
