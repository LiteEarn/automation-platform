"""CommissionTracker — record and report affiliate commissions.

Captures the first affiliate commission (MVP goal) and every commission after
it: recording is idempotent by provider reference, statuses track the
lifecycle, and ``summary`` reports what has been earned (Story-007).
"""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from app.affiliate.models.affiliate_commission import AffiliateCommission, CommissionStatus
from app.affiliate.repositories.base import AffiliateCommissionRepository


class CommissionTracker:
    """Track affiliate commissions against a persistence repository."""

    def __init__(
        self,
        commission_repo: AffiliateCommissionRepository,
        default_currency: str = "BRL",
    ) -> None:
        self._repo = commission_repo
        self._default_currency = default_currency or "BRL"

    def record(
        self,
        *,
        product_id: int,
        provider: str,
        amount: float,
        affiliate_link_id: int | None = None,
        promotion_id: int | None = None,
        post_id: int | None = None,
        currency: str = "",
        status: CommissionStatus = CommissionStatus.PENDING,
        reference: str = "",
        recorded_at: datetime | None = None,
    ) -> AffiliateCommission:
        """Record a commission, returning the existing one for a duplicate reference.

        Recording is idempotent: when *reference* is non-empty and a commission
        with that reference already exists, the existing record is returned and
        nothing new is persisted.
        """
        if reference:
            existing = self._repo.find_by_reference(reference)
            if existing is not None:
                logger.info("Commission reference {} already recorded; skipping", reference)
                return existing

        commission = AffiliateCommission(
            affiliate_link_id=affiliate_link_id,
            product_id=product_id,
            provider=provider,
            promotion_id=promotion_id,
            post_id=post_id,
            amount=amount,
            currency=currency or self._default_currency,
            status=status,
            reference=reference,
            recorded_at=recorded_at or datetime.now(timezone.utc),
        )
        saved = self._repo.save(commission)
        logger.info(
            "Recorded commission id={} provider={} amount={:.2f} {}",
            saved.id,
            saved.provider,
            saved.amount,
            saved.currency,
        )
        return saved

    def update_status(self, commission_id: int, status: CommissionStatus) -> AffiliateCommission:
        """Transition a commission to a new status."""
        found = self._repo.find_by_id(commission_id)
        if found is None:
            raise ValueError(f"Commission with id {commission_id} not found")
        found.status = status
        updated = self._repo.update(found)
        logger.info("Commission id={} status -> {}", updated.id, status.value)
        return updated

    def list(self, provider: str = "", status: str = "") -> list[AffiliateCommission]:
        """List commissions, optionally filtered by provider and/or status."""
        return self._repo.list(provider=provider, status=status)

    def count(self) -> int:
        """Total number of recorded commissions."""
        return self._repo.count()

    def count_by_status(self) -> dict[str, int]:
        """Commissions grouped by status."""
        return self._repo.count_by_status()

    def total_confirmed(self) -> float:
        """Sum of confirmed and paid commission amounts."""
        return self._repo.sum_amount(
            [CommissionStatus.CONFIRMED.value, CommissionStatus.PAID.value]
        )

    def summary(self) -> dict:
        """A summary dict for reporting (total, per-status, earned amount)."""
        return {
            "total": self._repo.count(),
            "by_status": self._repo.count_by_status(),
            "total_confirmed": self._repo.sum_amount(
                [CommissionStatus.CONFIRMED.value, CommissionStatus.PAID.value]
            ),
        }
