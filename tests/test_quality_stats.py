"""Tests for the quality statistics service."""

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.quality_report import QualityReport, QualityStatus
from app.quality.stats import QualityRunStats, QualityStatsService, ValidatorMetric


def _report(score: float, issues: list[str] | None = None) -> QualityReport:
    return QualityReport(
        product_id=1,
        overall_score=score,
        status=QualityStatus.from_score(score),
        issues=issues or [],
        warnings=[],
    )


class TestValidatorMetric:
    def test_avg_time(self) -> None:
        metric = ValidatorMetric(validator="image", executions=4, total_time_ms=200.0)
        assert metric.avg_time_ms == 50.0

    def test_avg_time_zero(self) -> None:
        metric = ValidatorMetric(validator="image")
        assert metric.avg_time_ms == 0.0


class TestQualityRunStats:
    def test_properties(self) -> None:
        stats = QualityRunStats(scores=[10, 90, 50])
        assert stats.average_score == 50.0
        assert stats.highest_score == 90.0
        assert stats.lowest_score == 10.0

    def test_empty_properties(self) -> None:
        stats = QualityRunStats()
        assert stats.average_score == 0.0
        assert stats.highest_score == 0.0
        assert stats.lowest_score == 0.0

    def test_to_dict(self) -> None:
        stats = QualityRunStats(
            products_validated=2,
            issues_count=1,
            warnings_count=3,
            passed_count=1,
            failed_count=1,
            scores=[80, 60],
        )
        d = stats.to_dict()
        assert d["products_validated"] == 2
        assert d["average_score"] == 70.0


class TestQualityStatsService:
    def setup_method(self) -> None:
        self.stats = QualityStatsService()

    def test_start_run(self) -> None:
        run_stats = self.stats.start_run()
        assert isinstance(run_stats, QualityRunStats)
        assert run_stats.products_validated == 0

    def test_record_report(self) -> None:
        self.stats.start_run()
        self.stats.record_report(1, _report(85.0))
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.products_validated == 1
        assert current.passed_count == 1
        assert current.scores == [85.0]

    def test_record_report_with_issues(self) -> None:
        self.stats.start_run()
        self.stats.record_report(1, _report(50.0, issues=["bad"]))
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.issues_count == 1
        assert current.failed_count == 1

    def test_record_validator(self) -> None:
        self.stats.start_run()
        self.stats.record_validator("image", elapsed_ms=5.0)
        self.stats.record_validator("image", elapsed_ms=15.0, failed=True)
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.results_count == 2
        metric = current.validator_metrics["image"]
        assert metric.executions == 2
        assert metric.total_time_ms == 20.0
        assert metric.failures == 1

    def test_finish_run(self) -> None:
        self.stats.start_run()
        self.stats.record_report(1, _report(80.0))
        finished = self.stats.finish_run()
        assert finished.products_validated == 1
        assert self.stats.get_current_stats() is None
        assert len(self.stats.get_history()) == 1

    def test_finish_run_no_current(self) -> None:
        result = self.stats.finish_run()
        assert isinstance(result, QualityRunStats)

    def test_multiple_runs(self) -> None:
        for _ in range(3):
            self.stats.start_run()
            self.stats.record_report(1, _report(75.0))
            self.stats.finish_run()
        assert len(self.stats.get_history()) == 3

    def test_get_summary(self) -> None:
        self.stats.start_run()
        self.stats.record_report(1, _report(80.0))
        self.stats.record_report(2, _report(60.0))
        self.stats.record_validator("image", elapsed_ms=10.0)
        self.stats.finish_run()

        summary = self.stats.get_summary()
        assert summary["total_runs"] == 1
        assert summary["total_products_validated"] == 2
        assert summary["average_score"] == 70.0
        assert summary["highest_score"] == 80.0
        assert summary["lowest_score"] == 60.0
        assert summary["validators"]["image"]["executions"] == 1

    def test_get_validator_metrics(self) -> None:
        self.stats.start_run()
        self.stats.record_validator("price", elapsed_ms=3.0)
        self.stats.finish_run()
        metrics = self.stats.get_validator_metrics()
        assert "price" in metrics
        assert metrics["price"].executions == 1
