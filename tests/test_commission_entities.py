"""Tests for the AffiliateCommission domain entity."""

from pydantic import ValidationError
import pytest

from app.affiliate.models.affiliate_commission import AffiliateCommission, CommissionStatus


class TestCommissionStatus:
    def test_values(self) -> None:
        assert CommissionStatus("pending").value == "pending"
        assert CommissionStatus("confirmed").value == "confirmed"
        assert CommissionStatus("paid").value == "paid"
        assert CommissionStatus("voided").value == "voided"


class TestAffiliateCommission:
    def test_create_commission(self) -> None:
        commission = AffiliateCommission(
            product_id=7,
            provider="amazon",
            amount=12.5,
        )
        assert commission.product_id == 7
        assert commission.provider == "amazon"
        assert commission.amount == 12.5

    def test_defaults(self) -> None:
        commission = AffiliateCommission(product_id=7, provider="shopee", amount=3.2)
        assert commission.id is None
        assert commission.affiliate_link_id is None
        assert commission.promotion_id is None
        assert commission.post_id is None
        assert commission.currency == "BRL"
        assert commission.status == CommissionStatus.PENDING
        assert commission.reference == ""
        assert commission.created_at is not None

    def test_from_attributes(self) -> None:
        commission = AffiliateCommission.model_validate(
            {
                "id": 3,
                "affiliate_link_id": 9,
                "product_id": 7,
                "provider": "amazon",
                "promotion_id": 2,
                "post_id": 1,
                "amount": 8.75,
                "currency": "USD",
                "status": "confirmed",
                "reference": "ref-123",
            }
        )
        assert commission.id == 3
        assert commission.affiliate_link_id == 9
        assert commission.promotion_id == 2
        assert commission.post_id == 1
        assert commission.currency == "USD"
        assert commission.status == CommissionStatus.CONFIRMED
        assert commission.reference == "ref-123"

    def test_negative_amount_rejected(self) -> None:
        with pytest.raises(ValidationError):
            AffiliateCommission(product_id=7, provider="amazon", amount=-1.0)
