"""Tests for the SQLAlchemy affiliate commission repository (SQLite persistence)."""

from pathlib import Path

import pytest

from app.affiliate.models.affiliate_commission import AffiliateCommission, CommissionStatus
from app.persistence.database import reset_engine
from app.persistence.models import Base
from app.persistence.repositories_affiliate import SQLAlchemyAffiliateCommissionRepository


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


@pytest.fixture
def repo() -> SQLAlchemyAffiliateCommissionRepository:
    return SQLAlchemyAffiliateCommissionRepository()


def _commission(**overrides) -> AffiliateCommission:
    defaults = {
        "product_id": 7,
        "provider": "amazon",
        "amount": 12.5,
    }
    defaults.update(overrides)
    return AffiliateCommission(**defaults)


class TestSaveAndFind:
    def test_save_round_trip(self, repo) -> None:
        saved = repo.save(_commission())
        assert saved.id is not None
        loaded = repo.find_by_id(saved.id)
        assert loaded is not None
        assert loaded.provider == "amazon"
        assert loaded.product_id == 7
        assert loaded.amount == 12.5

    def test_save_optional_fields(self, repo) -> None:
        saved = repo.save(
            _commission(
                affiliate_link_id=9,
                promotion_id=2,
                post_id=1,
                currency="USD",
                status=CommissionStatus.CONFIRMED,
                reference="ref-123",
            )
        )
        loaded = repo.find_by_id(saved.id)
        assert loaded.affiliate_link_id == 9
        assert loaded.promotion_id == 2
        assert loaded.post_id == 1
        assert loaded.currency == "USD"
        assert loaded.status == CommissionStatus.CONFIRMED
        assert loaded.reference == "ref-123"

    def test_update_persists_status_change(self, repo) -> None:
        saved = repo.save(_commission())
        saved.status = CommissionStatus.PAID
        updated = repo.update(saved)
        assert updated.status == CommissionStatus.PAID
        assert repo.find_by_id(saved.id).status == CommissionStatus.PAID

    def test_find_by_reference(self, repo) -> None:
        repo.save(_commission(reference="ref-a"))
        repo.save(_commission(provider="shopee", reference="ref-b"))
        assert repo.find_by_reference("ref-b").provider == "shopee"
        assert repo.find_by_reference("missing") is None


class TestQuerying:
    def test_list_filters(self, repo) -> None:
        repo.save(_commission(product_id=1))
        repo.save(_commission(product_id=2, provider="shopee"))
        repo.save(_commission(product_id=3, status=CommissionStatus.CONFIRMED))
        assert len(repo.list()) == 3
        assert len(repo.list(provider="shopee")) == 1
        assert len(repo.list(status="confirmed")) == 1
        assert len(repo.list(provider="amazon", status="confirmed")) == 1

    def test_find_all_orders_by_id_desc(self, repo) -> None:
        a = repo.save(_commission(product_id=1))
        b = repo.save(_commission(product_id=2))
        assert [c.id for c in repo.find_all()] == [b.id, a.id]

    def test_count(self, repo) -> None:
        assert repo.count() == 0
        repo.save(_commission(product_id=1))
        repo.save(_commission(product_id=2))
        assert repo.count() == 2

    def test_count_by_status(self, repo) -> None:
        repo.save(_commission(product_id=1))
        repo.save(_commission(product_id=2, status=CommissionStatus.CONFIRMED))
        repo.save(_commission(product_id=3, status=CommissionStatus.PAID))
        assert repo.count_by_status() == {"pending": 1, "confirmed": 1, "paid": 1}

    def test_sum_amount(self, repo) -> None:
        repo.save(_commission(product_id=1, amount=5.0))
        repo.save(_commission(product_id=2, amount=6.0, status=CommissionStatus.CONFIRMED))
        repo.save(_commission(product_id=3, amount=7.0, status=CommissionStatus.PAID))
        repo.save(_commission(product_id=4, amount=8.0, status=CommissionStatus.VOIDED))
        assert repo.sum_amount(["confirmed", "paid"]) == pytest.approx(13.0)
        assert repo.sum_amount(["pending"]) == pytest.approx(5.0)
        assert repo.sum_amount(["missing"]) == pytest.approx(0.0)
