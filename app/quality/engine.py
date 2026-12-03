"""QualityEngine — orchestrates validation, scoring, persistence and metrics.

The engine runs a list of independent validators against a product (and an
optional promotion), aggregates the results through the
:class:`ScoringEngine`, produces a :class:`QualityReport`, persists it
through the report repository (when provided) and records metrics through
the :class:`QualityStatsService`.

The engine never generates affiliate links, calls AI services, publishes,
filters or deletes data.
"""

from __future__ import annotations

import time

from loguru import logger

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.quality_report import QualityReport, QualityStatus
from app.quality.domain.validation import ValidationResult
from app.quality.repositories.base import QualityReportRepository
from app.quality.scoring import ScoringEngine
from app.quality.stats import QualityRunStats, QualityStatsService
from app.quality.validators.base import QualityValidator

ENGINE_VERSION = "1.0.0"


class QualityEngine:
    """Evaluate product quality and persist quality reports."""

    def __init__(
        self,
        validators: list[QualityValidator],
        scoring_engine: ScoringEngine,
        report_repo: QualityReportRepository | None = None,
        minimum_score: float = 70.0,
        engine_version: str = ENGINE_VERSION,
        stats_service: QualityStatsService | None = None,
    ) -> None:
        if not validators:
            raise ValueError("QualityEngine requires at least one validator")
        self._validators = list(validators)
        self._scoring = scoring_engine
        self._report_repo = report_repo
        self._minimum_score = minimum_score
        self._engine_version = engine_version
        self._stats = stats_service or QualityStatsService()

    @property
    def validators(self) -> list[QualityValidator]:
        """Return the configured validators."""
        return list(self._validators)

    @property
    def stats_service(self) -> QualityStatsService:
        """Return the statistics service."""
        return self._stats

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> QualityReport:
        """Validate a single product and return (and persist) its report.

        Args:
            product: The product to validate.
            promotion: Optional associated promotion.

        Returns:
            The generated :class:`QualityReport`.
        """
        start = time.monotonic()
        results = self._run_validators(product, promotion)
        overall = self._scoring.score(results)
        report = self._build_report(product, promotion, results, overall)

        if self._report_repo is not None:
            report = self._report_repo.save(report)

        elapsed_ms = (time.monotonic() - start) * 1000
        self._stats.record_report(product.id, report, elapsed_ms)
        logger.info(
            "Quality report for product {}: score={} status={} ({:.0f} ms)",
            product.id,
            report.overall_score,
            report.status.value,
            elapsed_ms,
        )
        return report

    def run(
        self,
        products: list[Product],
        promotions_by_product: dict[int, Promotion] | None = None,
    ) -> QualityRunStats:
        """Validate a batch of products and return run statistics.

        Args:
            products: Products to validate.
            promotions_by_product: Optional mapping of product id to the
                promotion to validate alongside it.

        Returns:
            The finished run's :class:`QualityRunStats`.
        """
        self._stats.start_run()
        start = time.monotonic()
        promotions = promotions_by_product or {}

        for product in products:
            try:
                self.validate(product, promotions.get(product.id))
            except Exception as exc:
                logger.error("Quality validation failed for product {}: {}", product.id, exc)

        return self._stats.finish_run()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _run_validators(
        self,
        product: Product,
        promotion: Promotion | None,
    ) -> list[ValidationResult]:
        """Execute every validator, converting exceptions into failures."""
        results: list[ValidationResult] = []
        for validator in self._validators:
            start = time.monotonic()
            try:
                result = validator.validate(product, promotion)
            except Exception as exc:
                logger.error(
                    "Quality validator '{}' failed for product {}: {}",
                    validator.name,
                    product.id,
                    exc,
                )
                result = ValidationResult(
                    validator=validator.name,
                    score=0.0,
                    passed=False,
                    message=f"Validator error: {exc}",
                    applicable=False,
                )
            results.append(result)
            self._stats.record_validator(
                validator.name,
                (time.monotonic() - start) * 1000,
                failed=result.applicable and not result.passed,
            )
        return results

    def _build_report(
        self,
        product: Product,
        promotion: Promotion | None,
        results: list[ValidationResult],
        overall: float,
    ) -> QualityReport:
        issues: list[str] = [r.message for r in results if r.applicable and not r.passed]
        warnings: list[str] = []
        for result in results:
            warnings.extend(result.warnings)
            if not result.applicable and result.message:
                warnings.append(result.message)

        return QualityReport(
            product_id=product.id,
            promotion_id=promotion.id if promotion is not None else None,
            overall_score=round(overall, 2),
            status=QualityStatus.from_score(overall),
            issues=issues,
            warnings=warnings,
            minimum_score=self._minimum_score,
            engine_version=self._engine_version,
            checks=results,
        )
