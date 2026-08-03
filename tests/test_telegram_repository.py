"""Tests for the SQLAlchemy telegram post repository (SQLite persistence)."""

from datetime import datetime, timedelta, timezone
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
from app.persistence.repositories_telegram import SQLAlchemyPostRepository
from app.telegram.models.promotion_post import PostStatus, PromotionPost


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
def seeded_promotion_id() -> int:
    """Persist a product + promotion and return the promotion id."""
    prod_repo = SQLAlchemyProductRepository()
    promo_repo = SQLAlchemyPromotionRepository()

    product = prod_repo.save(
        Product(
            title="Product One",
            store="amazon",
            product_url="https://www.amazon.com.br/dp/B0TEST",
            hash="telegram-seed-hash",
        )
    )
    promo = promo_repo.save(
        Promotion(
            product_id=product.id,
            source="promobit",
            promotion_url="https://promobit.com/ofertas/1",
            hash="telegram-seed-promo-hash",
        )
    )
    return promo.id


class TestSQLAlchemyPostRepository:
    def test_save_and_find_by_id(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        post = repo.save(
            PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="hello")
        )

        assert post.id is not None
        loaded = repo.find_by_id(post.id)
        assert loaded is not None
        assert loaded.promotion_id == seeded_promotion_id
        assert loaded.status == PostStatus.QUEUED

    def test_save_round_trips_affiliate_url(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        post = repo.save(
            PromotionPost(
                promotion_id=seeded_promotion_id,
                chat_id="@c",
                text="hello",
                affiliate_url="https://aff.example/buy",
            )
        )

        loaded = repo.find_by_id(post.id)

        assert loaded is not None
        assert loaded.affiliate_url == "https://aff.example/buy"

    def test_update_tracks_status(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        post = repo.save(
            PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="hello")
        )
        post.status = PostStatus.SENT
        post.sent_at = datetime.now(timezone.utc)
        post.telegram_message_id = "msg-42"
        post.attempts = 2

        updated = repo.update(post)

        assert updated.status == PostStatus.SENT
        assert updated.telegram_message_id == "msg-42"
        assert updated.attempts == 2
        assert repo.find_by_id(post.id).status == PostStatus.SENT

    def test_update_without_id_raises(self) -> None:
        repo = SQLAlchemyPostRepository()
        with pytest.raises(ValueError):
            repo.update(PromotionPost(promotion_id=1, chat_id="@c", text="x"))

    def test_find_by_promotion(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="a"))
        repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="b"))

        posts = repo.find_by_promotion(seeded_promotion_id)

        assert len(posts) == 2
        assert {p.text for p in posts} == {"a", "b"}

    def test_find_queued(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="a"))
        sent = repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="b"))
        sent.status = PostStatus.SENT
        repo.update(sent)

        queued = repo.find_queued()

        assert len(queued) == 1
        assert queued[0].text == "a"

    def test_find_queued_due(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        now = datetime.now(timezone.utc)
        repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="due-now"))
        repo.save(
            PromotionPost(
                promotion_id=seeded_promotion_id,
                chat_id="@c",
                text="due-later",
                scheduled_at=now + timedelta(hours=5),
            )
        )
        repo.save(
            PromotionPost(
                promotion_id=seeded_promotion_id,
                chat_id="@c",
                text="past",
                scheduled_at=now - timedelta(hours=5),
            )
        )

        due = repo.find_queued_due(now)

        assert {p.text for p in due} == {"due-now", "past"}

    def test_count_and_count_by_status(self, seeded_promotion_id) -> None:
        repo = SQLAlchemyPostRepository()
        repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="a"))
        failed = repo.save(PromotionPost(promotion_id=seeded_promotion_id, chat_id="@c", text="b"))
        failed.status = PostStatus.FAILED
        failed.error = "boom"
        repo.update(failed)

        assert repo.count() == 2
        assert repo.count_by_status() == {"queued": 1, "failed": 1}
