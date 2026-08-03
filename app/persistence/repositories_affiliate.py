"""Concrete affiliate repository implementations (SQLAlchemy 2).

Implements the abstract interfaces from ``app.affiliate.repositories.base``.
"""

from __future__ import annotations

from sqlalchemy import func

from app.affiliate.models.affiliate_commission import AffiliateCommission, CommissionStatus
from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
from app.affiliate.repositories.base import (
    AffiliateCommissionRepository,
    AffiliateLinkRepository,
    AffiliateProgramRepository,
)
from app.persistence.database import get_session
from app.persistence.models import (
    AffiliateCommissionModel,
    AffiliateLinkModel,
    AffiliateProgramModel,
)


def _program_to_entity(m: AffiliateProgramModel) -> AffiliateProgram:
    """Convert an ORM model to a domain entity."""
    return AffiliateProgram(
        id=m.id,
        provider=m.provider,
        name=m.name,
        enabled=m.enabled,
        api_key=m.api_key,
        api_secret=m.api_secret,
        access_token=m.access_token,
        refresh_token=m.refresh_token,
        configuration=m.configuration,
        status=ProgramStatus(m.status),
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _link_to_entity(m: AffiliateLinkModel) -> AffiliateLink:
    """Convert an ORM model to a domain entity."""
    return AffiliateLink(
        id=m.id,
        product_id=m.product_id,
        provider=m.provider,
        original_url=m.original_url,
        affiliate_url=m.affiliate_url,
        campaign=m.campaign,
        sub_id=m.sub_id,
        short_url=m.short_url,
        metadata=m.metadata_json,
        status=LinkStatus(m.status),
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _commission_to_entity(m: AffiliateCommissionModel) -> AffiliateCommission:
    """Convert an ORM model to a domain entity."""
    return AffiliateCommission(
        id=m.id,
        affiliate_link_id=m.affiliate_link_id,
        product_id=m.product_id,
        provider=m.provider,
        promotion_id=m.promotion_id,
        post_id=m.post_id,
        amount=m.amount,
        currency=m.currency,
        status=CommissionStatus(m.status),
        reference=m.reference,
        recorded_at=m.recorded_at,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


class SQLAlchemyAffiliateProgramRepository(AffiliateProgramRepository):
    """SQLAlchemy implementation of AffiliateProgramRepository."""

    def find_by_provider(self, provider: str) -> AffiliateProgram | None:
        with get_session() as session:
            model = session.query(AffiliateProgramModel).filter_by(provider=provider).first()
            return _program_to_entity(model) if model else None

    def find_enabled(self) -> list[AffiliateProgram]:
        with get_session() as session:
            models = session.query(AffiliateProgramModel).filter_by(enabled=True).all()
            return [_program_to_entity(m) for m in models]

    def save(self, program: AffiliateProgram) -> AffiliateProgram:
        with get_session() as session:
            model = AffiliateProgramModel(
                provider=program.provider,
                name=program.name,
                enabled=program.enabled,
                api_key=program.api_key,
                api_secret=program.api_secret,
                access_token=program.access_token,
                refresh_token=program.refresh_token,
                configuration=program.configuration,
                status=program.status.value,
                created_at=program.created_at,
                updated_at=program.updated_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _program_to_entity(model)

    def update(self, program: AffiliateProgram) -> AffiliateProgram:
        if program.id is None:
            raise ValueError("Cannot update program without an id")
        with get_session() as session:
            model = session.query(AffiliateProgramModel).get(program.id)
            if model is None:
                raise ValueError(f"Program with id {program.id} not found")
            model.name = program.name
            model.enabled = program.enabled
            model.api_key = program.api_key
            model.api_secret = program.api_secret
            model.access_token = program.access_token
            model.refresh_token = program.refresh_token
            model.configuration = program.configuration
            model.status = program.status.value
            model.updated_at = program.updated_at
            session.commit()
            session.refresh(model)
            return _program_to_entity(model)

    def find_all(self) -> list[AffiliateProgram]:
        with get_session() as session:
            models = session.query(AffiliateProgramModel).all()
            return [_program_to_entity(m) for m in models]


class SQLAlchemyAffiliateLinkRepository(AffiliateLinkRepository):
    """SQLAlchemy implementation of AffiliateLinkRepository."""

    def save(self, link: AffiliateLink) -> AffiliateLink:
        with get_session() as session:
            model = AffiliateLinkModel(
                product_id=link.product_id,
                provider=link.provider,
                original_url=link.original_url,
                affiliate_url=link.affiliate_url,
                campaign=link.campaign,
                sub_id=link.sub_id,
                short_url=link.short_url,
                metadata_json=link.metadata,
                status=link.status.value,
                created_at=link.created_at,
                updated_at=link.updated_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _link_to_entity(model)

    def update(self, link: AffiliateLink) -> AffiliateLink:
        if link.id is None:
            raise ValueError("Cannot update link without an id")
        with get_session() as session:
            model = session.query(AffiliateLinkModel).get(link.id)
            if model is None:
                raise ValueError(f"Link with id {link.id} not found")
            model.affiliate_url = link.affiliate_url
            model.short_url = link.short_url
            model.metadata_json = link.metadata
            model.status = link.status.value
            model.updated_at = link.updated_at
            session.commit()
            session.refresh(model)
            return _link_to_entity(model)

    def find_by_product(self, product_id: int) -> list[AffiliateLink]:
        with get_session() as session:
            models = session.query(AffiliateLinkModel).filter_by(product_id=product_id).all()
            return [_link_to_entity(m) for m in models]

    def find_by_provider(self, provider: str) -> list[AffiliateLink]:
        with get_session() as session:
            models = session.query(AffiliateLinkModel).filter_by(provider=provider).all()
            return [_link_to_entity(m) for m in models]

    def exists(self, product_id: int, provider: str, campaign: str = "") -> bool:
        with get_session() as session:
            query = session.query(func.count(AffiliateLinkModel.id)).filter_by(
                product_id=product_id, provider=provider
            )
            if campaign:
                query = query.filter_by(campaign=campaign)
            return query.scalar() > 0

    def find_one(self, product_id: int, provider: str, campaign: str = "") -> AffiliateLink | None:
        with get_session() as session:
            query = session.query(AffiliateLinkModel).filter_by(
                product_id=product_id, provider=provider
            )
            if campaign:
                query = query.filter_by(campaign=campaign)
            model = query.first()
            return _link_to_entity(model) if model else None

    def find_all(self) -> list[AffiliateLink]:
        with get_session() as session:
            models = session.query(AffiliateLinkModel).all()
            return [_link_to_entity(m) for m in models]

    def count(self) -> int:
        with get_session() as session:
            return session.query(func.count(AffiliateLinkModel.id)).scalar() or 0

    def count_by_provider(self) -> dict[str, int]:
        with get_session() as session:
            results = (
                session.query(AffiliateLinkModel.provider, func.count(AffiliateLinkModel.id))
                .group_by(AffiliateLinkModel.provider)
                .all()
            )
            return {provider: count for provider, count in results}

    def find_product_ids_with_link(self, provider: str) -> set[int]:
        with get_session() as session:
            results = (
                session.query(AffiliateLinkModel.product_id)
                .filter_by(provider=provider)
                .distinct()
                .all()
            )
            return {row[0] for row in results}

    def find_product_ids_with_any_link(self) -> set[int]:
        with get_session() as session:
            results = (
                session.query(AffiliateLinkModel.product_id)
                .distinct()
                .all()
            )
            return {row[0] for row in results}

    def delete_by_product(self, product_id: int) -> int:
        with get_session() as session:
            count = (
                session.query(AffiliateLinkModel)
                .filter_by(product_id=product_id)
                .delete(synchronize_session="fetch")
            )
            session.commit()
            return count


class SQLAlchemyAffiliateCommissionRepository(AffiliateCommissionRepository):
    """SQLAlchemy implementation of AffiliateCommissionRepository."""

    def save(self, commission: AffiliateCommission) -> AffiliateCommission:
        with get_session() as session:
            model = AffiliateCommissionModel(
                affiliate_link_id=commission.affiliate_link_id,
                product_id=commission.product_id,
                provider=commission.provider,
                promotion_id=commission.promotion_id,
                post_id=commission.post_id,
                amount=commission.amount,
                currency=commission.currency,
                status=commission.status.value,
                reference=commission.reference,
                recorded_at=commission.recorded_at,
                created_at=commission.created_at,
                updated_at=commission.updated_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _commission_to_entity(model)

    def update(self, commission: AffiliateCommission) -> AffiliateCommission:
        if commission.id is None:
            raise ValueError("Cannot update commission without an id")
        with get_session() as session:
            model = session.query(AffiliateCommissionModel).get(commission.id)
            if model is None:
                raise ValueError(f"Commission with id {commission.id} not found")
            model.affiliate_link_id = commission.affiliate_link_id
            model.product_id = commission.product_id
            model.provider = commission.provider
            model.promotion_id = commission.promotion_id
            model.post_id = commission.post_id
            model.amount = commission.amount
            model.currency = commission.currency
            model.status = commission.status.value
            model.reference = commission.reference
            model.recorded_at = commission.recorded_at
            model.updated_at = commission.updated_at
            session.commit()
            session.refresh(model)
            return _commission_to_entity(model)

    def find_by_id(self, commission_id: int) -> AffiliateCommission | None:
        with get_session() as session:
            model = session.query(AffiliateCommissionModel).get(commission_id)
            return _commission_to_entity(model) if model else None

    def find_by_reference(self, reference: str) -> AffiliateCommission | None:
        with get_session() as session:
            model = session.query(AffiliateCommissionModel).filter_by(reference=reference).first()
            return _commission_to_entity(model) if model else None

    def list(self, provider: str = "", status: str = "") -> list[AffiliateCommission]:
        with get_session() as session:
            query = session.query(AffiliateCommissionModel)
            if provider:
                query = query.filter_by(provider=provider)
            if status:
                query = query.filter_by(status=status)
            models = query.order_by(
                AffiliateCommissionModel.recorded_at.desc(),
                AffiliateCommissionModel.id.desc(),
            ).all()
            return [_commission_to_entity(m) for m in models]

    def find_all(self) -> list[AffiliateCommission]:
        with get_session() as session:
            models = session.query(AffiliateCommissionModel).order_by(
                AffiliateCommissionModel.id.desc()
            ).all()
            return [_commission_to_entity(m) for m in models]

    def count(self) -> int:
        with get_session() as session:
            return session.query(func.count(AffiliateCommissionModel.id)).scalar() or 0

    def count_by_status(self) -> dict[str, int]:
        with get_session() as session:
            results = (
                session.query(AffiliateCommissionModel.status, func.count(AffiliateCommissionModel.id))
                .group_by(AffiliateCommissionModel.status)
                .all()
            )
            return {status: count for status, count in results}

    def sum_amount(self, statuses: list[str]) -> float:
        with get_session() as session:
            value = (
                session.query(func.coalesce(func.sum(AffiliateCommissionModel.amount), 0.0))
                .filter(AffiliateCommissionModel.status.in_(statuses))
                .scalar()
            )
            return float(value or 0.0)
