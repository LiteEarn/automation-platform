"""Tests for the CollectorService orchestration."""

from pathlib import Path

import pytest

from app.collectors.base import BaseCollector, RawPromotion
from app.core.config import AppConfig
from app.persistence.database import get_session_factory, reset_engine
from app.persistence.models import Base
from app.persistence.repositories import (
    SQLAlchemyProductRepository,
    SQLAlchemyPromotionRepository,
)
from app.services.collector_service import CollectorService, CollectorStats, ExecutionStats


@pytest.fixture(autouse=True)
def _setup_db(tmp_path: Path) -> None:  # type: ignore[misc]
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


class TestCollectorStats:
    """Tests for CollectorStats dataclass."""

    def test_default_values(self) -> None:
        cs = CollectorStats(source="test")
        assert cs.collected == 0
        assert cs.errors == 0

    def test_with_error(self) -> None:
        cs = CollectorStats(source="test", errors=1)
        assert cs.errors == 1


class TestExecutionStats:
    """Tests for ExecutionStats dataclass."""

    def test_total_collected(self) -> None:
        stats = ExecutionStats(
            collector_stats=[
                CollectorStats(source="a", collected=10),
                CollectorStats(source="b", collected=20),
            ]
        )
        assert stats.total_collected == 30


class TestCollectorService:
    """Tests for CollectorService."""

    def test_run_with_no_collectors(self) -> None:
        product_repo = SQLAlchemyProductRepository()
        promotion_repo = SQLAlchemyPromotionRepository()
        config = AppConfig()
        config.collectors.promobit = False
        config.collectors.pelando = False
        config.collectors.gatry = False

        service = CollectorService(config, product_repo, promotion_repo)
        stats = service.run()

        assert stats.total_collected == 0
        assert stats.execution_time >= 0

    def test_get_stats(self) -> None:
        product_repo = SQLAlchemyProductRepository()
        promotion_repo = SQLAlchemyPromotionRepository()
        config = AppConfig()
        config.collectors.promobit = False
        config.collectors.pelando = False
        config.collectors.gatry = False

        service = CollectorService(config, product_repo, promotion_repo)

        assert product_repo.count() == 0
        assert promotion_repo.count() == 0
