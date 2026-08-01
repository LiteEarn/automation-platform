"""Tests for the database layer and repositories."""

from pathlib import Path

import pytest

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.persistence.database import get_session_factory, reset_engine
from app.persistence.models import Base
from app.persistence.repositories import (
    SQLAlchemyProductRepository,
    SQLAlchemyPromotionRepository,
)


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


class TestProductRepository:
    """Tests for SQLAlchemyProductRepository."""

    def test_save_and_find_by_hash(self) -> None:
        repo = SQLAlchemyProductRepository()

        product = Product(
            title="Test Product",
            store="amazon",
            product_url="https://amazon.com.br/test",
            hash="abc123",
        )
        saved = repo.save(product)

        assert saved.id is not None
        found = repo.find_by_hash("abc123")
        assert found is not None
        assert found.title == "Test Product"

    def test_find_by_url(self) -> None:
        repo = SQLAlchemyProductRepository()

        product = Product(
            title="URL Product",
            store="test",
            product_url="https://example.com/product",
            hash="url123",
        )
        repo.save(product)

        found = repo.find_by_url("https://example.com/product")
        assert found is not None
        assert found.title == "URL Product"

    def test_find_by_hash_returns_none(self) -> None:
        repo = SQLAlchemyProductRepository()
        assert repo.find_by_hash("nonexistent") is None

    def test_count(self) -> None:
        repo = SQLAlchemyProductRepository()

        assert repo.count() == 0
        repo.save(Product(title="A", store="s", product_url="https://a.com", hash="h1"))
        repo.save(Product(title="B", store="s", product_url="https://b.com", hash="h2"))
        assert repo.count() == 2

    def test_find_all(self) -> None:
        repo = SQLAlchemyProductRepository()

        repo.save(Product(title="X", store="s", product_url="https://x.com", hash="hx"))
        repo.save(Product(title="Y", store="s", product_url="https://y.com", hash="hy"))

        all_products = repo.find_all()
        assert len(all_products) == 2


class TestPromotionRepository:
    """Tests for SQLAlchemyPromotionRepository."""

    def test_save_and_exists(self) -> None:
        prod_repo = SQLAlchemyProductRepository()
        promo_repo = SQLAlchemyPromotionRepository()

        product = Product(title="P", store="s", product_url="https://p.com", hash="ph")
        saved = prod_repo.save(product)

        promo = Promotion(
            product_id=saved.id,
            source="promobit",
            promotion_url="https://promobit.com/ofertas/p",
            hash="promo_hash_1",
        )
        promo_repo.save(promo)

        assert promo_repo.exists("promo_hash_1") is True
        assert promo_repo.exists("nonexistent") is False

    def test_find_latest(self) -> None:
        prod_repo = SQLAlchemyProductRepository()
        promo_repo = SQLAlchemyPromotionRepository()

        product = Product(title="P", store="s", product_url="https://p.com", hash="ph2")
        saved = prod_repo.save(product)

        for i in range(5):
            promo_repo.save(
                Promotion(
                    product_id=saved.id,
                    source="test",
                    promotion_url=f"https://test.com/{i}",
                    hash=f"hash_{i}",
                )
            )

        latest = promo_repo.find_latest(limit=3)
        assert len(latest) == 3

    def test_count_by_source(self) -> None:
        prod_repo = SQLAlchemyProductRepository()
        promo_repo = SQLAlchemyPromotionRepository()

        product = Product(title="P", store="s", product_url="https://p.com", hash="ph3")
        saved = prod_repo.save(product)

        for i in range(3):
            promo_repo.save(
                Promotion(
                    product_id=saved.id,
                    source="promobit",
                    promotion_url=f"https://promobit.com/{i}",
                    hash=f"pb_{i}",
                )
            )
        promo_repo.save(
            Promotion(
                product_id=saved.id,
                source="pelando",
                promotion_url="https://pelando.com/1",
                hash="pl_1",
            )
        )

        counts = promo_repo.count_by_source()
        assert counts["promobit"] == 3
        assert counts["pelando"] == 1
