"""Concrete repository implementations (SQLAlchemy 2).

These classes implement the abstract interfaces defined in
``app.domain.repositories`` and are the only place in the
codebase that imports SQLAlchemy models.
"""

from __future__ import annotations

from sqlalchemy import func

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.domain.repositories.base import ProductRepository, PromotionRepository
from app.persistence.database import get_session
from app.persistence.models import ProductModel, PromotionModel


def _product_to_entity(m: ProductModel) -> Product:
    """Convert a ProductModel ORM instance to a Product domain entity."""
    return Product(
        id=m.id,
        external_id=m.external_id,
        title=m.title,
        brand=m.brand,
        category=m.category,
        store=m.store,
        product_url=m.product_url,
        original_url=m.original_url,
        store_url=m.store_url,
        resolution_status=m.resolution_status,
        image_url=m.image_url,
        hash=m.hash,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _promotion_to_entity(m: PromotionModel) -> Promotion:
    """Convert a PromotionModel ORM instance to a Promotion domain entity."""
    from app.domain.entities.promotion import PromotionStatus

    return Promotion(
        id=m.id,
        product_id=m.product_id,
        source=m.source,
        promotion_url=m.promotion_url,
        current_price=m.current_price,
        original_price=m.original_price,
        discount_percentage=m.discount_percentage,
        currency=m.currency,
        posted_at=m.posted_at,
        collected_at=m.collected_at,
        status=PromotionStatus(m.status),
        hash=m.hash,
    )


class SQLAlchemyProductRepository(ProductRepository):
    """SQLAlchemy implementation of ProductRepository."""

    def find_by_hash(self, product_hash: str) -> Product | None:
        """Find a product by its deterministic hash."""
        with get_session() as session:
            model = session.query(ProductModel).filter_by(hash=product_hash).first()
            return _product_to_entity(model) if model else None

    def find_by_url(self, product_url: str) -> Product | None:
        """Find a product by its URL."""
        with get_session() as session:
            model = session.query(ProductModel).filter_by(product_url=product_url).first()
            return _product_to_entity(model) if model else None

    def save(self, product: Product) -> Product:
        """Persist a new product."""
        with get_session() as session:
            model = ProductModel(
                external_id=product.external_id,
                title=product.title,
                brand=product.brand,
                category=product.category,
                store=product.store,
                product_url=product.product_url,
                original_url=product.original_url,
                store_url=product.store_url,
                resolution_status=product.resolution_status,
                image_url=product.image_url,
                hash=product.hash,
                created_at=product.created_at,
                updated_at=product.updated_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _product_to_entity(model)

    def update(self, product: Product) -> Product:
        """Update an existing product."""
        if product.id is None:
            raise ValueError("Cannot update product without an id")
        with get_session() as session:
            model = session.query(ProductModel).get(product.id)
            if model is None:
                raise ValueError(f"Product with id {product.id} not found")
            model.title = product.title
            model.brand = product.brand
            model.category = product.category
            model.store = product.store
            model.product_url = product.product_url
            model.original_url = product.original_url
            model.store_url = product.store_url
            model.resolution_status = product.resolution_status
            model.image_url = product.image_url
            model.updated_at = product.updated_at
            session.commit()
            session.refresh(model)
            return _product_to_entity(model)

    def find_all(self) -> list[Product]:
        """Retrieve all products."""
        with get_session() as session:
            models = session.query(ProductModel).all()
            return [_product_to_entity(m) for m in models]

    def count(self) -> int:
        """Count total products."""
        with get_session() as session:
            return session.query(func.count(ProductModel.id)).scalar() or 0


class SQLAlchemyPromotionRepository(PromotionRepository):
    """SQLAlchemy implementation of PromotionRepository."""

    def exists(self, promotion_hash: str) -> bool:
        """Check if a promotion with the given hash already exists."""
        with get_session() as session:
            return (
                session.query(func.count(PromotionModel.id))
                .filter_by(hash=promotion_hash)
                .scalar()
                > 0
            )

    def save(self, promotion: Promotion) -> Promotion:
        """Persist a new promotion."""
        with get_session() as session:
            model = PromotionModel(
                product_id=promotion.product_id,
                source=promotion.source,
                promotion_url=promotion.promotion_url,
                current_price=promotion.current_price,
                original_price=promotion.original_price,
                discount_percentage=promotion.discount_percentage,
                currency=promotion.currency,
                posted_at=promotion.posted_at,
                collected_at=promotion.collected_at,
                status=promotion.status.value,
                hash=promotion.hash,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _promotion_to_entity(model)

    def find_latest(self, limit: int = 50) -> list[Promotion]:
        """Find the latest promotions."""
        with get_session() as session:
            models = (
                session.query(PromotionModel)
                .order_by(PromotionModel.collected_at.desc())
                .limit(limit)
                .all()
            )
            return [_promotion_to_entity(m) for m in models]

    def find_all(self) -> list[Promotion]:
        """Retrieve all promotions."""
        with get_session() as session:
            models = session.query(PromotionModel).all()
            return [_promotion_to_entity(m) for m in models]

    def count(self) -> int:
        """Count total promotions."""
        with get_session() as session:
            return session.query(func.count(PromotionModel.id)).scalar() or 0

    def count_by_source(self) -> dict[str, int]:
        """Count promotions grouped by source."""
        with get_session() as session:
            results = (
                session.query(PromotionModel.source, func.count(PromotionModel.id))
                .group_by(PromotionModel.source)
                .all()
            )
            return {source: count for source, count in results}
