"""Tests for the QualityEngine orchestrator."""

import pytest

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.engine import ENGINE_VERSION, QualityEngine
from app.quality.scoring import ScoringEngine
from app.quality.stats import QualityStatsService
from app.quality.validators import QualityValidator, build_default_validators
from app.quality.validators.image_validator import ImageValidator


class _AlwaysPass(QualityValidator):
    name = "pass"

    def validate(self, product: Product, promotion: Promotion | None = None) -> ValidationResult:
        return self._result(100, "ok")


class _AlwaysFail(QualityValidator):
    name = "fail"

    def validate(self, product: Product, promotion: Promotion | None = None) -> ValidationResult:
        return self._result(0, "bad")


class _NotApplicable(QualityValidator):
    name = "na"

    def validate(self, product: Product, promotion: Promotion | None = None) -> ValidationResult:
        return self._result(0, "not applicable", applicable=False)


class _Exploding(QualityValidator):
    name = "explode"

    def validate(self, product: Product, promotion: Promotion | None = None) -> ValidationResult:
        raise RuntimeError("boom")


def _product(**overrides) -> Product:
    defaults = {
        "id": 1,
        "title": "Product One",
        "store": "amazon",
        "product_url": "https://www.amazon.com.br/dp/B0TEST",
        "store_url": "https://www.amazon.com.br/dp/B0TEST",
        "category": "Phones",
        "image_url": "https://img.example.com/x.jpg",
        "hash": "h1",
    }
    defaults.update(overrides)
    return Product(**defaults)


class TestQualityEngine:
    def test_requires_validators(self) -> None:
        with pytest.raises(ValueError):
            QualityEngine([], ScoringEngine())

    def test_perfect_report(self) -> None:
        engine = QualityEngine([_AlwaysPass()], ScoringEngine({"pass": 1}))
        report = engine.validate(_product())
        assert report.overall_score == 100.0
        assert report.status.value == "excellent"
        assert report.issues == []
        assert report.passes is True
        assert report.product_id == 1
        assert report.engine_version == ENGINE_VERSION

    def test_issue_and_failure(self) -> None:
        engine = QualityEngine(
            [_AlwaysPass(), _AlwaysFail()],
            ScoringEngine({"pass": 1, "fail": 1}),
            minimum_score=70.0,
        )
        report = engine.validate(_product())
        assert report.overall_score == 50.0
        assert report.status.value == "poor"
        assert report.issues == ["bad"]
        assert report.passes is False

    def test_not_applicable_renormalized(self) -> None:
        engine = QualityEngine(
            [_AlwaysPass(), _NotApplicable()],
            ScoringEngine({"pass": 1, "na": 1}),
        )
        report = engine.validate(_product())
        assert report.overall_score == 100.0
        assert "not applicable" in report.warnings

    def test_validator_exception_recorded(self) -> None:
        engine = QualityEngine([_Exploding()], ScoringEngine({"explode": 1}))
        report = engine.validate(_product())
        assert report.overall_score == 0.0
        assert report.status.value == "invalid"
        assert report.checks[0].message.startswith("Validator error")

    def test_report_has_checks(self) -> None:
        engine = QualityEngine([_AlwaysPass()], ScoringEngine({"pass": 1}))
        report = engine.validate(_product())
        assert len(report.checks) == 1
        assert report.checks[0].validator == "pass"
        assert report.checks[0].score == 100

    def test_persist_via_repo(self) -> None:
        saved: dict = {}

        class _Repo:
            def save(self, report):
                saved["report"] = report
                return report

        engine = QualityEngine(
            [_AlwaysPass()], ScoringEngine({"pass": 1}), report_repo=_Repo()
        )
        engine.validate(_product())
        assert saved["report"] is not None
        assert saved["report"].product_id == 1

    def test_promotion_reference(self) -> None:
        promo = Promotion(
            id=7,
            product_id=1,
            source="promobit",
            promotion_url="https://promobit.com/x",
        )
        engine = QualityEngine([_AlwaysPass()], ScoringEngine({"pass": 1}))
        report = engine.validate(_product(), promotion=promo)
        assert report.promotion_id == 7

    def test_custom_minimum_and_version(self) -> None:
        engine = QualityEngine(
            [_AlwaysPass()],
            ScoringEngine({"pass": 1}),
            minimum_score=80.0,
            engine_version="2.0.0",
        )
        report = engine.validate(_product())
        assert report.minimum_score == 80.0
        assert report.engine_version == "2.0.0"
        assert report.passes is True

    def test_run_batch(self) -> None:
        stats = QualityStatsService()
        engine = QualityEngine(
            [_AlwaysPass()], ScoringEngine({"pass": 1}), stats_service=stats
        )
        products = [_product(id=i, hash=f"h{i}") for i in (1, 2, 3)]
        run_stats = engine.run(products)
        assert run_stats.products_validated == 3
        assert run_stats.passed_count == 3
        assert stats.get_summary()["total_products_validated"] == 3

    def test_run_tolerates_failures(self) -> None:
        engine = QualityEngine([_Exploding()], ScoringEngine({"explode": 1}))
        products = [_product(id=i, hash=f"h{i}") for i in (1, 2)]
        run_stats = engine.run(products)
        assert run_stats.products_validated == 2

    def test_run_with_promotions_map(self) -> None:
        engine = QualityEngine([_AlwaysPass()], ScoringEngine({"pass": 1}))
        products = [_product(id=1)]
        promo = Promotion(
            id=3, product_id=1, source="promobit", promotion_url="https://promobit.com/x"
        )
        run_stats = engine.run(products, promotions_by_product={1: promo})
        assert run_stats.products_validated == 1

    def test_real_validators_integration(self) -> None:
        validators = [v for v in build_default_validators() if v.name != "image"]
        validators.append(ImageValidator(check_reachable=False))
        engine = QualityEngine(validators, ScoringEngine())
        report = engine.validate(_product())
        assert report.overall_score > 0
        assert len(report.checks) == 9
        assert report.status.value in {"excellent", "good", "fair", "poor", "invalid"}
