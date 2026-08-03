"""Concrete Telegram post repository implementation (SQLAlchemy 2).

Implements the abstract interface from ``app.telegram.repositories.base``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func

from app.persistence.database import get_session
from app.persistence.models import PublicationEventModel, TelegramPostModel
from app.telegram.models.promotion_post import PostStatus, PromotionPost
from app.telegram.models.publication_event import PublicationEvent
from app.telegram.repositories.base import PostRepository, PublicationEventRepository


def _post_to_entity(m: TelegramPostModel) -> PromotionPost:
    """Convert a TelegramPostModel ORM instance to a PromotionPost entity."""
    return PromotionPost(
        id=m.id,
        promotion_id=m.promotion_id,
        chat_id=m.chat_id,
        text=m.text,
        status=PostStatus(m.status),
        scheduled_at=m.scheduled_at,
        sent_at=m.sent_at,
        telegram_message_id=m.telegram_message_id,
        error=m.error,
        attempts=m.attempts,
        affiliate_url=m.affiliate_url,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _fill_model(m: TelegramPostModel, post: PromotionPost) -> TelegramPostModel:
    """Copy entity fields onto an ORM model instance."""
    m.promotion_id = post.promotion_id
    m.chat_id = post.chat_id
    m.text = post.text
    m.status = post.status.value
    m.scheduled_at = post.scheduled_at
    m.sent_at = post.sent_at
    m.telegram_message_id = post.telegram_message_id
    m.error = post.error
    m.attempts = post.attempts
    m.affiliate_url = post.affiliate_url
    m.updated_at = post.updated_at
    return m


class SQLAlchemyPostRepository(PostRepository):
    """SQLAlchemy implementation of PostRepository."""

    def save(self, post: PromotionPost) -> PromotionPost:
        with get_session() as session:
            model = TelegramPostModel()
            _fill_model(model, post)
            model.created_at = post.created_at
            session.add(model)
            session.commit()
            session.refresh(model)
            return _post_to_entity(model)

    def update(self, post: PromotionPost) -> PromotionPost:
        if post.id is None:
            raise ValueError("Cannot update post without an id")
        with get_session() as session:
            model = session.get(TelegramPostModel, post.id)
            if model is None:
                raise ValueError(f"Post with id {post.id} not found")
            _fill_model(model, post)
            session.commit()
            session.refresh(model)
            return _post_to_entity(model)

    def find_by_id(self, post_id: int) -> PromotionPost | None:
        with get_session() as session:
            model = session.get(TelegramPostModel, post_id)
            return _post_to_entity(model) if model else None

    def find_by_promotion(self, promotion_id: int) -> list[PromotionPost]:
        with get_session() as session:
            models = (
                session.query(TelegramPostModel)
                .filter_by(promotion_id=promotion_id)
                .order_by(TelegramPostModel.created_at.desc())
                .all()
            )
            return [_post_to_entity(m) for m in models]

    def find_queued(self) -> list[PromotionPost]:
        with get_session() as session:
            models = (
                session.query(TelegramPostModel)
                .filter_by(status=PostStatus.QUEUED.value)
                .order_by(TelegramPostModel.created_at.desc())
                .all()
            )
            return [_post_to_entity(m) for m in models]

    def find_queued_due(self, now: datetime) -> list[PromotionPost]:
        with get_session() as session:
            models = (
                session.query(TelegramPostModel)
                .filter(
                    TelegramPostModel.status == PostStatus.QUEUED.value,
                    (TelegramPostModel.scheduled_at.is_(None))
                    | (TelegramPostModel.scheduled_at <= now),
                )
                .order_by(TelegramPostModel.created_at.asc())
                .all()
            )
            return [_post_to_entity(m) for m in models]

    def find_all(self) -> list[PromotionPost]:
        with get_session() as session:
            models = (
                session.query(TelegramPostModel)
                .order_by(TelegramPostModel.created_at.desc())
                .all()
            )
            return [_post_to_entity(m) for m in models]

    def count(self) -> int:
        with get_session() as session:
            return session.query(func.count(TelegramPostModel.id)).scalar() or 0

    def count_by_status(self) -> dict[str, int]:
        with get_session() as session:
            results = (
                session.query(TelegramPostModel.status, func.count(TelegramPostModel.id))
                .group_by(TelegramPostModel.status)
                .all()
            )
            return {status: count for status, count in results}


def _event_to_entity(m: PublicationEventModel) -> PublicationEvent:
    """Convert a PublicationEventModel ORM instance to a PublicationEvent entity."""
    return PublicationEvent(
        id=m.id,
        post_id=m.post_id,
        promotion_id=m.promotion_id,
        status=PostStatus(m.status),
        detail=m.detail,
        created_at=m.created_at,
    )


class SQLAlchemyPublicationEventRepository(PublicationEventRepository):
    """SQLAlchemy implementation of PublicationEventRepository."""

    def save(self, event: PublicationEvent) -> PublicationEvent:
        with get_session() as session:
            model = PublicationEventModel(
                post_id=event.post_id,
                promotion_id=event.promotion_id,
                status=event.status.value,
                detail=event.detail,
                created_at=event.created_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _event_to_entity(model)

    def find_by_post(self, post_id: int) -> list[PublicationEvent]:
        with get_session() as session:
            models = (
                session.query(PublicationEventModel)
                .filter_by(post_id=post_id)
                .order_by(PublicationEventModel.created_at.asc(), PublicationEventModel.id.asc())
                .all()
            )
            return [_event_to_entity(m) for m in models]

    def find_by_promotion(self, promotion_id: int) -> list[PublicationEvent]:
        with get_session() as session:
            models = (
                session.query(PublicationEventModel)
                .filter_by(promotion_id=promotion_id)
                .order_by(PublicationEventModel.created_at.asc(), PublicationEventModel.id.asc())
                .all()
            )
            return [_event_to_entity(m) for m in models]

    def find_all(self, limit: int | None = None) -> list[PublicationEvent]:
        with get_session() as session:
            query = session.query(PublicationEventModel).order_by(
                PublicationEventModel.created_at.desc(),
                PublicationEventModel.id.desc(),
            )
            if limit is not None:
                query = query.limit(limit)
            models = query.all()
            return [_event_to_entity(m) for m in models]

    def count(self) -> int:
        with get_session() as session:
            return session.query(func.count(PublicationEventModel.id)).scalar() or 0

    def count_by_status(self) -> dict[str, int]:
        with get_session() as session:
            results = (
                session.query(PublicationEventModel.status, func.count(PublicationEventModel.id))
                .group_by(PublicationEventModel.status)
                .all()
            )
            return {status: count for status, count in results}
