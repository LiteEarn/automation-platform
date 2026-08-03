"""Tests for the CommissionTracker service."""

from datetime import datetime, timezone

import pytest

from app.affiliate.models.affiliate_commission import AffiliateCommission, CommissionStatus
from app.affiliate.services.commission_tracker import CommissionTracker


class _FakeCommissionRepo:
    """In-memory AffiliateCommissionRepository stub for deterministic tests."""

    def __init__(self) -> None:
        self._next_id = 1
        self._rows: dict[int, AffiliateCommission] = {}

    def save(self, commission: AffiliateCommission) -> AffiliateCommission:
        saved = commission.model_copy(update={"id": self._next_id})
        self._next_id += 1
        self._rows[saved.id] = saved
        return saved

    def update(self, commission: AffiliateCommission) -> AffiliateCommission:
        if commission.id is None:
            raise ValueError("Cannot update commission without an id")
        self._rows[commission.id] = commission
        return commission

    def find_by_id(self, commission_id: int) -> AffiliateCommission | None:
        return self._rows.get(commission_id)

    def find_by_reference(self, reference: str) -> AffiliateCommission | None:
        for row in self._rows.values():
            if row.reference == reference:
                return row
        return None

    def list(self, provider: str = "", status: str = "") -> list[AffiliateCommission]:
        rows = list(self._rows.values())
        if provider:
            rows = [r for r in rows if r.provider == provider]
        if status:
            rows = [r for r in rows if r.status.value == status]
        return sorted(rows, key=lambda r: r.id, reverse=True)

    def find_all(self) -> list[AffiliateCommission]:
        return list(self._rows.values())

    def count(self) -> int:
        return len(self._rows)

    def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in self._rows.values():
            counts[row.status.value] = counts.get(row.status.value, 0) + 1
        return counts

    def sum_amount(self, statuses: list[str]) -> float:
        return sum(r.amount for r in self._rows.values() if r.status.value in statuses)


@pytest.fixture
def tracker() -> tuple[CommissionTracker, _FakeCommissionRepo]:
    repo = _FakeCommissionRepo()
    return CommissionTracker(repo, default_currency="BRL"), repo


class TestRecord:
    def test_record_persists_with_default_currency(self, tracker) -> None:
        tracker_service, repo = tracker
        commission = tracker_service.record(product_id=7, provider="amazon", amount=12.5)
        assert commission.id == 1
        assert commission.product_id == 7
        assert commission.currency == "BRL"
        assert commission.status == CommissionStatus.PENDING
        assert repo.count() == 1

    def test_record_uses_explicit_currency(self, tracker) -> None:
        tracker_service, _ = tracker
        commission = tracker_service.record(
            product_id=7, provider="amazon", amount=9.99, currency="USD"
        )
        assert commission.currency == "USD"

    def test_record_dedupes_by_reference(self, tracker) -> None:
        tracker_service, repo = tracker
        first = tracker_service.record(
            product_id=7, provider="amazon", amount=5.0, reference="ref-1"
        )
        second = tracker_service.record(
            product_id=7, provider="amazon", amount=5.0, reference="ref-1"
        )
        assert second.id == first.id
        assert repo.count() == 1

    def test_record_without_reference_allows_duplicates(self, tracker) -> None:
        tracker_service, repo = tracker
        tracker_service.record(product_id=7, provider="amazon", amount=5.0)
        tracker_service.record(product_id=7, provider="amazon", amount=5.0)
        assert repo.count() == 2

    def test_record_with_explicit_status_and_links(self, tracker) -> None:
        tracker_service, _ = tracker
        commission = tracker_service.record(
            product_id=7,
            provider="amazon",
            amount=42.0,
            affiliate_link_id=9,
            promotion_id=2,
            post_id=1,
            status=CommissionStatus.CONFIRMED,
        )
        assert commission.affiliate_link_id == 9
        assert commission.promotion_id == 2
        assert commission.post_id == 1
        assert commission.status == CommissionStatus.CONFIRMED


class TestUpdateStatus:
    def test_update_status_transitions(self, tracker) -> None:
        tracker_service, _ = tracker
        commission = tracker_service.record(product_id=7, provider="amazon", amount=5.0)
        updated = tracker_service.update_status(commission.id, CommissionStatus.PAID)
        assert updated.status == CommissionStatus.PAID

    def test_update_status_missing_raises(self, tracker) -> None:
        tracker_service, _ = tracker
        with pytest.raises(ValueError):
            tracker_service.update_status(999, CommissionStatus.PAID)


class TestListingAndSummary:
    def test_list_filters_by_provider_and_status(self, tracker) -> None:
        tracker_service, _ = tracker
        tracker_service.record(product_id=1, provider="amazon", amount=5.0)
        tracker_service.record(product_id=2, provider="shopee", amount=6.0)
        tracker_service.record(
            product_id=3, provider="amazon", amount=7.0, status=CommissionStatus.CONFIRMED
        )
        assert len(tracker_service.list()) == 3
        assert len(tracker_service.list(provider="amazon")) == 2
        assert len(tracker_service.list(status="confirmed")) == 1
        assert len(tracker_service.list(provider="amazon", status="confirmed")) == 1

    def test_count_and_count_by_status(self, tracker) -> None:
        tracker_service, _ = tracker
        tracker_service.record(product_id=1, provider="amazon", amount=5.0)
        tracker_service.record(
            product_id=2, provider="shopee", amount=6.0, status=CommissionStatus.CONFIRMED
        )
        tracker_service.record(
            product_id=3, provider="amazon", amount=7.0, status=CommissionStatus.PAID
        )
        assert tracker_service.count() == 3
        assert tracker_service.count_by_status() == {
            "pending": 1,
            "confirmed": 1,
            "paid": 1,
        }

    def test_total_confirmed_sums_only_confirmed_and_paid(self, tracker) -> None:
        tracker_service, _ = tracker
        tracker_service.record(product_id=1, provider="amazon", amount=5.0)
        tracker_service.record(
            product_id=2, provider="shopee", amount=6.0, status=CommissionStatus.CONFIRMED
        )
        tracker_service.record(
            product_id=3, provider="amazon", amount=7.0, status=CommissionStatus.PAID
        )
        tracker_service.record(
            product_id=4, provider="shopee", amount=8.0, status=CommissionStatus.VOIDED
        )
        assert tracker_service.total_confirmed() == pytest.approx(13.0)

    def test_summary_shape(self, tracker) -> None:
        tracker_service, _ = tracker
        tracker_service.record(product_id=1, provider="amazon", amount=5.0)
        summary = tracker_service.summary()
        assert summary["total"] == 1
        assert summary["by_status"] == {"pending": 1}
        assert summary["total_confirmed"] == pytest.approx(0.0)


class TestDefaultCurrency:
    def test_custom_default_currency(self) -> None:
        repo = _FakeCommissionRepo()
        tracker_service = CommissionTracker(repo, default_currency="USD")
        commission = tracker_service.record(product_id=1, provider="amazon", amount=3.0)
        assert commission.currency == "USD"

    def test_recorded_at_defaults_to_utc(self, tracker) -> None:
        tracker_service, _ = tracker
        commission = tracker_service.record(product_id=1, provider="amazon", amount=3.0)
        assert commission.recorded_at.tzinfo == timezone.utc
        assert isinstance(commission.recorded_at, datetime)
