"""Tests for the quality report repository (SQLite persistence)."""

from pathlib import Path

import pytest

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.persistence.database import reset_engine
from app.persistence.models import Base
from app.persistence.repositories import (
    SQLAlchemyProductRepository,
    SQLAlchemyPromotionRepository,
)
from app.persistence.repositories_quality import SQLAlchemyQualityReportRepository
from app.quality.domain.quality_report import QualityReport, QualityStatus


@pytest.fixture(autouse=True)
def _setup_db(tmp_path: Path) -> None:
    """Create a fresh in-memory SQLite database for each test."""
    reset_engine()
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite:///:memory:", echo=False, future=True)
    Base.metadata.create_all(bind=engine)

    import app.persistence.database as db_mod

    db_mod._engine = engine  # type: ignore[attr-defined]
    db_mod._SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)  # type: ignore[attr-defined]

    yield

    engine.dispose()
    reset_engine()


def _seed_product_and_promotion() -> tuple[Product, Promotion]:
    prod_repo = SQLAlchemyProductRepository()
    promo_repo = SQLAlchemyPromotionRepository()

    product = prod_repo.save(
        Product(
            title="Product One",
            store="amazon",
            product_url="https://www.amazon.com.br/dp/B0TEST",
            hash="seed-hash",
        )
    )
    promo = promo_repo.save(
        Promotion(
            product_id=product.id,
            source="promobit",
            promotion_url="https://promobit.com/ofertas/1",
            hash="seed-promo-hash",
        )
    )
    return product, promo


def _make_report(product_id: int, score: float) -> QualityReport:
    return QualityReport(
        product_id=product_id,
        overall_score=score,
        status=QualityStatus.from_score(score),
        issues=["sample issue"],
        warnings=["sample warning"],
        minimum_score=70.0,
        engine_version="1.0.0",
    )


class TestQualityReportRepository:
    def test_save_and_find_by_product(self) -> None:
        product, _ = _seed_product_and_promotion()
        repo = SQLAlchemyQualityReportRepository()

        saved = repo.save(_make_report(product.id, 85.0))
        assert saved.id is not None
        assert saved.status == QualityStatus.GOOD

        found = repo.find_by_product(product.id)
        assert len(found) == 1
        assert found[0].overall_score == 85.0
        assert found[0].issues == ["sample issue"]
        assert found[0].warnings == ["sample warning"]

    def test_find_latest_by_product(self) -> None:
        product, _ = _seed_product_and_promotion()
        repo = SQLAlchemyQualityReportRepository()

        repo.save(_make_report(product.id, 60.0))
        latest = repo.save(_make_report(product.id, 95.0))

        found = repo.find_latest_by_product(product.id)
        assert found is not None
        assert found.id == latest.id
        assert found.overall_score == 95.0

    def test_find_latest_by_product_none(self) -> None:
        repo = SQLAlchemyQualityReportRepository()
        assert repo.find_latest_by_product(999) is None

    def test_count(self) -> None:
        product, _ = _seed_product_and_promotion()
        repo = SQLAlchemyQualityReportRepository()
        assert repo.count() == 0
        repo.save(_make_report(product.id, 80.0))
        repo.save(_make_report(product.id, 90.0))
        assert repo.count() == 2

    def test_find_all_and_latest(self) -> None:
        product, _ = _seed_product_and_promotion()
        repo = SQLAlchemyQualityReportRepository()
        repo.save(_make_report(product.id, 80.0))
        repo.save(_make_report(product.id, 90.0))

        all_reports = repo.find_all()
        assert len(all_reports) == 2
        assert len(repo.find_latest(limit=1)) == 1

    def test_count_by_status(self) -> None:
        product, _ = _seed_product_and_promotion()
        repo = SQLAlchemyQualityReportRepository()
        repo.save(_make_report(product.id, 80.0))  # good
        repo.save(_make_report(product.id, 30.0))  # invalid
        repo.save(_make_report(product.id, 95.0))  # excellent

        counts = repo.count_by_status()
        assert counts["good"] == 1
        assert counts["invalid"] == 1
        assert counts["excellent"] == 1

    def test_promotion_id_persisted(self) -> None:
        product, promo = _seed_product_and_promotion()
        repo = SQLAlchemyQualityReportRepository()

        report = QualityReport(
            product_id=product.id,
            promotion_id=promo.id,
            overall_score=77.0,
            status=QualityStatus.GOOD,
        )
        saved = repo.save(report)
        assert saved.promotion_id == promo.id
        assert saved.product_id == product.id
