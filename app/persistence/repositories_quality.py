"""Concrete quality report repository implementation (SQLAlchemy 2).

Implements the abstract interface from ``app.quality.repositories.base``.
"""

from __future__ import annotations

from sqlalchemy import func

from app.persistence.database import get_session
from app.persistence.models import QualityReportModel
from app.quality.domain.quality_report import QualityReport, QualityStatus
from app.quality.repositories.base import QualityReportRepository


def _quality_report_to_entity(m: QualityReportModel) -> QualityReport:
    """Convert an ORM model to a domain entity."""
    return QualityReport(
        id=m.id,
        product_id=m.product_id,
        promotion_id=m.promotion_id,
        overall_score=m.overall_score,
        status=QualityStatus(m.status),
        issues=list(m.issues or []),
        warnings=list(m.warnings or []),
        minimum_score=m.minimum_score,
        engine_version=m.engine_version,
        validated_at=m.validated_at,
    )


class SQLAlchemyQualityReportRepository(QualityReportRepository):
    """SQLAlchemy implementation of QualityReportRepository."""

    def save(self, report: QualityReport) -> QualityReport:
        """Persist a new report and return it with a generated id."""
        with get_session() as session:
            model = QualityReportModel(
                product_id=report.product_id,
                promotion_id=report.promotion_id,
                overall_score=report.overall_score,
                status=report.status.value,
                issues=list(report.issues),
                warnings=list(report.warnings),
                minimum_score=report.minimum_score,
                engine_version=report.engine_version,
                validated_at=report.validated_at,
            )
            session.add(model)
            session.commit()
            session.refresh(model)
            return _quality_report_to_entity(model)

    def find_by_product(self, product_id: int, limit: int = 5) -> list[QualityReport]:
        """Return the most recent reports for a product."""
        with get_session() as session:
            models = (
                session.query(QualityReportModel)
                .filter_by(product_id=product_id)
                .order_by(QualityReportModel.validated_at.desc())
                .limit(limit)
                .all()
            )
            return [_quality_report_to_entity(m) for m in models]

    def find_latest(self, limit: int = 50) -> list[QualityReport]:
        """Return the most recent reports."""
        with get_session() as session:
            models = (
                session.query(QualityReportModel)
                .order_by(QualityReportModel.validated_at.desc())
                .limit(limit)
                .all()
            )
            return [_quality_report_to_entity(m) for m in models]

    def find_all(self) -> list[QualityReport]:
        """Return every stored report."""
        with get_session() as session:
            models = session.query(QualityReportModel).all()
            return [_quality_report_to_entity(m) for m in models]

    def count(self) -> int:
        """Return the total number of stored reports."""
        with get_session() as session:
            return session.query(func.count(QualityReportModel.id)).scalar() or 0

    def count_by_status(self) -> dict[str, int]:
        """Return a mapping of status name to report count."""
        with get_session() as session:
            results = (
                session.query(QualityReportModel.status, func.count(QualityReportModel.id))
                .group_by(QualityReportModel.status)
                .all()
            )
            return {status: count for status, count in results}

    def find_latest_by_product(self, product_id: int) -> QualityReport | None:
        """Return the single latest report for a product, or None."""
        with get_session() as session:
            model = (
                session.query(QualityReportModel)
                .filter_by(product_id=product_id)
                .order_by(QualityReportModel.validated_at.desc())
                .first()
            )
            return _quality_report_to_entity(model) if model else None
