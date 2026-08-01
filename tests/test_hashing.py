"""Tests for hashing utilities."""

from app.core.hashing import product_hash, promotion_hash


class TestProductHash:
    def test_same_inputs_same_hash(self) -> None:
        h1 = product_hash("amazon", "https://amazon.com.br/product/123")
        h2 = product_hash("amazon", "https://amazon.com.br/product/123")
        assert h1 == h2

    def test_different_store_different_hash(self) -> None:
        h1 = product_hash("amazon", "https://amazon.com.br/product/123")
        h2 = product_hash("magazine-luiza", "https://amazon.com.br/product/123")
        assert h1 != h2

    def test_different_url_different_hash(self) -> None:
        h1 = product_hash("amazon", "https://amazon.com.br/product/123")
        h2 = product_hash("amazon", "https://amazon.com.br/product/456")
        assert h1 != h2

    def test_case_insensitive(self) -> None:
        h1 = product_hash("Amazon", "https://Amazon.com.br/Product/123")
        h2 = product_hash("amazon", "https://amazon.com.br/product/123")
        assert h1 == h2

    def test_returns_64_char_hex(self) -> None:
        h = product_hash("store", "https://url.com")
        assert len(h) == 64
        assert all(c in "0123456789abcdef" for c in h)


class TestPromotionHash:
    def test_same_inputs_same_hash(self) -> None:
        h1 = promotion_hash(1, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        h2 = promotion_hash(1, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        assert h1 == h2

    def test_different_product_id_different_hash(self) -> None:
        h1 = promotion_hash(1, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        h2 = promotion_hash(2, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        assert h1 != h2

    def test_different_price_different_hash(self) -> None:
        h1 = promotion_hash(1, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        h2 = promotion_hash(1, 149.90, "https://promo.com/1", "2025-01-01T00:00:00")
        assert h1 != h2

    def test_different_url_different_hash(self) -> None:
        h1 = promotion_hash(1, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        h2 = promotion_hash(1, 99.90, "https://promo.com/2", "2025-01-01T00:00:00")
        assert h1 != h2

    def test_returns_64_char_hex(self) -> None:
        h = promotion_hash(1, 99.90, "https://promo.com/1", "2025-01-01T00:00:00")
        assert len(h) == 64
