"""Tests for the SQLAlchemy publication event repository (SQLite persistence)."""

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
from app.persistence.repositories_telegram import (
    SQLAlchemyPostRepository,
    SQLAlchemyPublicationEventRepository,
)
from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.models.publication_event import PublicationEvent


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
def seeded_post_id() -> int:
    """Persist a product + promotion + post and return the post id."""
    prod_repo = SQLAlchemyProductRepository()
    promo_repo = SQLAlchemyPromotionRepository()
    post_repo = SQLAlchemyPostRepository()

    product = prod_repo.save(
        Product(
            title="History Product",
            store="amazon",
            product_url="https://www.amazon.com.br/dp/B0TEST",
            hash="history-seed-hash",
        )
    )
    promo = promo_repo.save(
        Promotion(
            product_id=product.id,
            source="promobit",
            promotion_url="https://promobit.com/ofertas/1",
            hash="history-seed-promo-hash",
        )
    )
    post = post_repo.save(
        PromotionPost(promotion_id=promo.id, chat_id="@x", text="queued", status=PostStatus.QUEUED)
    )
    return post.id


@pytest.fixture
def repo() -> SQLAlchemyPublicationEventRepository:
    return SQLAlchemyPublicationEventRepository()


def _event(post_id: int, promotion_id: int, status: PostStatus, detail: str = "") -> PublicationEvent:
    return PublicationEvent(post_id=post_id, promotion_id=promotion_id, status=status, detail=detail)


class TestSaveAndFind:
    def test_save_round_trip(self, repo, seeded_post_id) -> None:
        saved = repo.save(_event(seeded_post_id, 1, PostStatus.QUEUED, detail="due now"))
        assert saved.id is not None
        assert saved.post_id == seeded_post_id
        assert saved.status == PostStatus.QUEUED
        assert saved.detail == "due now"

    def test_find_by_post_is_chronological(self, repo, seeded_post_id) -> None:
        repo.save(_event(seeded_post_id, 1, PostStatus.QUEUED))
        repo.save(_event(seeded_post_id, 1, PostStatus.SENT))
        events = repo.find_by_post(seeded_post_id)
        assert [e.status for e in events] == [PostStatus.QUEUED, PostStatus.SENT]

    def test_find_by_promotion(self, repo, seeded_post_id) -> None:
        repo.save(_event(seeded_post_id, 1, PostStatus.QUEUED))
        repo.save(_event(seeded_post_id, 2, PostStatus.QUEUED))
        assert len(repo.find_by_promotion(2)) == 1
        assert len(repo.find_by_promotion(1)) == 1

    def test_find_all_returns_newest_first_with_limit(self, repo, seeded_post_id) -> None:
        first = repo.save(_event(seeded_post_id, 1, PostStatus.QUEUED))
        second = repo.save(_event(seeded_post_id, 1, PostStatus.SENT))
        third = repo.save(_event(seeded_post_id, 1, PostStatus.FAILED))
        all_events = repo.find_all()
        assert [e.id for e in all_events] == [third.id, second.id, first.id]
        assert [e.id for e in repo.find_all(limit=1)] == [third.id]


class TestAggregates:
    def test_count(self, repo, seeded_post_id) -> None:
        assert repo.count() == 0
        repo.save(_event(seeded_post_id, 1, PostStatus.QUEUED))
        repo.save(_event(seeded_post_id, 1, PostStatus.SENT))
        assert repo.count() == 2

    def test_count_by_status(self, repo, seeded_post_id) -> None:
        repo.save(_event(seeded_post_id, 1, PostStatus.QUEUED))
        repo.save(_event(seeded_post_id, 1, PostStatus.SENT))
        repo.save(_event(seeded_post_id, 1, PostStatus.SENT))
        assert repo.count_by_status() == {"queued": 1, "sent": 2}
