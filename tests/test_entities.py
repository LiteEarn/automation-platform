"""Tests for domain entities."""

from datetime import datetime, timezone

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion, PromotionStatus


class TestProduct:
    def test_create_product(self) -> None:
        product = Product(title="iPhone 15", store="amazon", product_url="https://amazon.com/iphone15")
        assert product.title == "iPhone 15"
        assert product.store == "amazon"

    def test_product_default_timestamps(self) -> None:
        product = Product(title="Test", store="test-store", product_url="https://test.com")
        assert product.created_at is not None
        assert product.updated_at is not None


class TestPromotion:
    def test_create_promotion(self) -> None:
        promo = Promotion(product_id=1, source="promobit", promotion_url="https://promobit.com/deal/1")
        assert promo.source == "promobit"
        assert promo.product_id == 1

    def test_promotion_status_enum(self) -> None:
        assert PromotionStatus.ACTIVE.value == "active"
        assert PromotionStatus.EXPIRED.value == "expired"
        assert PromotionStatus.UNKNOWN.value == "unknown"
