"""Tests for the normalisation service."""

from datetime import datetime, timezone

from app.collectors.base import RawPromotion
from app.services.normalization_service import NormalizationService


class TestNormalizationService:
    def setup_method(self) -> None:
        self.svc = NormalizationService()

    def test_normalize_valid_promotion(self) -> None:
        raw = RawPromotion(source="promobit", title="iPhone 15", product_url="https://promobit.com/ofertas/iphone", promotion_url="https://promobit.com/ofertas/iphone", store="Magazine Luiza", current_price=5999.00, original_price=8999.00, currency="BRL")
        result = self.svc.normalize_one(raw)
        assert result is not None
        product, promotion = result
        assert product.title == "iPhone 15"
        assert product.store == "Magazine Luiza"
        assert promotion.current_price == 5999.00

    def test_normalize_empty_title_returns_none(self) -> None:
        raw = RawPromotion(source="promobit", title="", product_url="https://example.com", promotion_url="https://example.com", store="test")
        assert self.svc.normalize_one(raw) is None

    def test_normalize_empty_store_returns_none(self) -> None:
        raw = RawPromotion(source="promobit", title="Product", product_url="https://example.com", promotion_url="https://example.com", store="")
        assert self.svc.normalize_one(raw) is None

    def test_store_normalised(self) -> None:
        raw = RawPromotion(source="promobit", title="Product", product_url="https://example.com", promotion_url="https://example.com", store="magalu")
        result = self.svc.normalize_one(raw)
        assert result is not None
        assert result[0].store == "Magazine Luiza"

    def test_negative_price_becomes_none(self) -> None:
        raw = RawPromotion(source="promobit", title="Product", product_url="https://example.com", promotion_url="https://example.com", store="test", current_price=-10.0)
        result = self.svc.normalize_one(raw)
        assert result is not None
        assert result[1].current_price is None

    def test_normalize_batch(self) -> None:
        raw_items = [RawPromotion(source="promobit", title=f"Product {i}", product_url=f"https://example.com/{i}", promotion_url=f"https://example.com/promo/{i}", store="test") for i in range(5)]
        results = self.svc.normalize_batch(raw_items)
        assert len(results) == 5

    def test_product_hash_generated(self) -> None:
        raw = RawPromotion(source="promobit", title="Product", product_url="https://example.com/product", promotion_url="https://example.com/promo", store="Amazon")
        result = self.svc.normalize_one(raw)
        assert result is not None
        assert len(result[0].hash) == 64

    def test_compute_promotion_hash(self) -> None:
        from app.domain.entities.promotion import Promotion
        promo = Promotion(product_id=1, source="test", promotion_url="https://example.com/promo", current_price=99.90, posted_at=datetime(2025, 1, 1, tzinfo=timezone.utc))
        h = self.svc.compute_promotion_hash(1, promo)
        assert len(h) == 64

    def test_normalize_product(self) -> None:
        raw = RawPromotion(source="promobit", title="Test Product", product_url="https://example.com/product", promotion_url="https://example.com/promo", store="Amazon")
        product = self.svc.normalize_product(raw)
        assert product.title == "Test Product"
        assert product.store == "Amazon"
        assert len(product.hash) == 64

    def test_normalize_promotion(self) -> None:
        raw = RawPromotion(source="promobit", title="Test", product_url="https://example.com/product", promotion_url="https://example.com/promo", store="Amazon", current_price=99.90)
        promo = self.svc.normalize_promotion(raw, product_id=1)
        assert promo.product_id == 1
        assert promo.source == "promobit"
        assert promo.current_price == 99.90
