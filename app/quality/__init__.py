"""Quality Engine — Module 03.

Evaluates the quality of collected Products and Promotions through a set of
independent, pluggable validators, produces a weighted overall score, and
persists a :class:`QualityReport` for every validated item.

The module follows the same Clean Architecture conventions as the rest of
the platform:

- **Domain** — entities (:class:`QualityReport`, :class:`QualityStatus`,
  :class:`ValidationResult`) and the abstract
  :class:`QualityReportRepository` interface.
- **Validators** — independent Strategy-pattern checks (canonical URL,
  title, price, image, store, category, promotion, duplicate,
  affiliate eligibility).
- **Scoring** — configurable weighted aggregation via
  :class:`ScoringEngine`.
- **Engine** — :class:`QualityEngine` orchestrates validation, scoring,
  report generation, persistence and metrics.

The engine is intentionally side-effect free with regard to the rest of the
platform: it never generates affiliate links, never publishes, never filters
and never deletes data.
"""

from __future__ import annotations

from app.quality.domain.quality_report import QualityReport, QualityStatus
from app.quality.domain.validation import ValidationResult
from app.quality.engine import QualityEngine
from app.quality.repositories.base import QualityReportRepository
from app.quality.scoring import DEFAULT_WEIGHTS, ScoringEngine
from app.quality.stats import QualityRunStats, QualityStatsService, ValidatorMetric
from app.quality.validators import build_default_validators

__all__ = [
    "DEFAULT_WEIGHTS",
    "QualityEngine",
    "QualityReport",
    "QualityReportRepository",
    "QualityRunStats",
    "QualityStatsService",
    "QualityStatus",
    "ScoringEngine",
    "ValidationResult",
    "ValidatorMetric",
    "build_default_validators",
]
