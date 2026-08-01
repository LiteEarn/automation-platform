"""Quality statistics service.

Tracks metrics across quality validation runs: per-validator execution
times and failures, plus score aggregation (average, highest, lowest) and
issue/warning counts. Mirrors the affiliate ``AffiliateStatsService`` API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from app.quality.domain.quality_report import QualityReport


@dataclass
class ValidatorMetric:
    """Accumulated metrics for a single validator."""

    validator: str
    executions: int = 0
    total_time_ms: float = 0.0
    failures: int = 0

    @property
    def avg_time_ms(self) -> float:
        """Average execution time in milliseconds."""
        return self.total_time_ms / self.executions if self.executions else 0.0


@dataclass
class QualityRunStats:
    """Statistics for a single quality validation run."""

    products_validated: int = 0
    results_count: int = 0
    issues_count: int = 0
    warnings_count: int = 0
    passed_count: int = 0
    failed_count: int = 0
    validation_time_ms: float = 0.0
    scores: list[float] = field(default_factory=list)
    validator_metrics: dict[str, ValidatorMetric] = field(default_factory=dict)

    @property
    def average_score(self) -> float:
        """Mean overall score across validated products."""
        if not self.scores:
            return 0.0
        return round(sum(self.scores) / len(self.scores), 2)

    @property
    def highest_score(self) -> float:
        """Highest overall score observed."""
        return round(max(self.scores), 2) if self.scores else 0.0

    @property
    def lowest_score(self) -> float:
        """Lowest overall score observed."""
        return round(min(self.scores), 2) if self.scores else 0.0

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly dictionary representation."""
        return {
            "products_validated": self.products_validated,
            "results_count": self.results_count,
            "issues_count": self.issues_count,
            "warnings_count": self.warnings_count,
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "validation_time_ms": round(self.validation_time_ms, 2),
            "average_score": self.average_score,
            "highest_score": self.highest_score,
            "lowest_score": self.lowest_score,
        }


class QualityStatsService:
    """Tracks statistics across quality validation operations."""

    def __init__(self) -> None:
        self._current: QualityRunStats | None = None
        self._history: list[QualityRunStats] = []
        self._validator_metrics: dict[str, ValidatorMetric] = {}

    def start_run(self) -> QualityRunStats:
        """Start a new run and return its stats object."""
        self._current = QualityRunStats()
        logger.info("QualityStats: run started")
        return self._current

    def record_report(
        self,
        product_id: int | None,
        report: QualityReport,
        elapsed_ms: float = 0.0,
    ) -> None:
        """Record the outcome of a validated product."""
        current = self._current
        if current is None:
            return
        current.products_validated += 1
        current.validation_time_ms += elapsed_ms
        current.scores.append(report.overall_score)
        current.issues_count += len(report.issues)
        current.warnings_count += len(report.warnings)
        if report.passes:
            current.passed_count += 1
        else:
            current.failed_count += 1

    def record_validator(self, name: str, elapsed_ms: float = 0.0, failed: bool = False) -> None:
        """Record a validator execution (time and failure)."""
        metric = self._get_validator_metric(name)
        metric.executions += 1
        metric.total_time_ms += elapsed_ms
        if failed:
            metric.failures += 1
        if self._current is not None:
            self._current.results_count += 1
            current_metric = self._current.validator_metrics.setdefault(
                name, ValidatorMetric(validator=name)
            )
            current_metric.executions += 1
            current_metric.total_time_ms += elapsed_ms
            if failed:
                current_metric.failures += 1

    def finish_run(self) -> QualityRunStats:
        """Finish the current run and archive it."""
        if self._current is None:
            return QualityRunStats()

        stats = self._current
        self._history.append(stats)
        self._current = None

        logger.info(
            "QualityStats: run finished - {} products, avg {:.1f}, {} issues, {} warnings in {:.0f} ms",
            stats.products_validated,
            stats.average_score,
            stats.issues_count,
            stats.warnings_count,
            stats.validation_time_ms,
        )
        return stats

    def get_current_stats(self) -> QualityRunStats | None:
        """Get the current in-progress run stats."""
        return self._current

    def get_history(self) -> list[QualityRunStats]:
        """Get all historical run stats."""
        return list(self._history)

    def get_validator_metrics(self) -> dict[str, ValidatorMetric]:
        """Get accumulated per-validator metrics."""
        return dict(self._validator_metrics)

    def get_summary(self) -> dict[str, Any]:
        """Aggregate summary across all recorded runs."""
        scores: list[float] = []
        total_products = 0
        total_issues = 0
        total_warnings = 0
        total_time = 0.0

        for run in self._history:
            total_products += run.products_validated
            total_issues += run.issues_count
            total_warnings += run.warnings_count
            total_time += run.validation_time_ms
            scores.extend(run.scores)

        return {
            "total_runs": len(self._history),
            "total_products_validated": total_products,
            "total_issues": total_issues,
            "total_warnings": total_warnings,
            "total_validation_time_ms": round(total_time, 2),
            "average_score": round(sum(scores) / len(scores), 2) if scores else 0.0,
            "highest_score": round(max(scores), 2) if scores else 0.0,
            "lowest_score": round(min(scores), 2) if scores else 0.0,
            "validators": {
                name: {
                    "executions": metric.executions,
                    "avg_time_ms": round(metric.avg_time_ms, 2),
                    "failures": metric.failures,
                }
                for name, metric in self._validator_metrics.items()
            },
        }

    def _get_validator_metric(self, name: str) -> ValidatorMetric:
        if name not in self._validator_metrics:
            self._validator_metrics[name] = ValidatorMetric(validator=name)
        return self._validator_metrics[name]
