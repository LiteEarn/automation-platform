"""Tests for the deduplication service."""

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.domain.repositories.base import ProductRepository, PromotionRepository
from app.services.deduplication_service import DeduplicationService
from app.services.normalization_service import NormalizationService


class FakeProductRepository(ProductRepository):
    def __init__(self) -> None:
        self._store: dict[str, Product] = {}
        self._next_id = 1

    def find_by_hash(self, hash_value: str) -> Product | None:
        return self._store.get(hash_value)

    def find_by_url(self, url: str) -> Product | None:
        for p in self._store.values():
            if p.product_url == url:
                return p
        return None

    def save(self, product: Product) -> Product:
        product.id = self._next_id
        self._next_id += 1
        self._store[product.hash] = product
        return product

    def update(self, product: Product) -> Product:
        self._store[product.hash] = product
        return product

    def find_all(self) -> list[Product]:
        return list(self._store.values())

    def count(self) -> int:
        return len(self._store)


class FakePromotionRepository(PromotionRepository):
    def __init__(self) -> None:
        self._store: dict[str, Promotion] = {}
        self._next_id = 1

    def exists(self, hash_value: str) -> bool:
        return hash_value in self._store

    def save(self, promotion: Promotion) -> Promotion:
        promotion.id = self._next_id
        self._next_id += 1
        self._store[promotion.hash] = promotion
        return promotion

    def find_latest(self, product_id=None, source=None, limit=50) -> list[Promotion]:
        items = list(self._store.values())
        return items[:limit]

    def find_all(self) -> list[Promotion]:
        return list(self._store.values())

    def count(self) -> int:
        return len(self._store)

    def count_by_source(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for p in self._store.values():
            result[p.source] = result.get(p.source, 0) + 1
        return result


class TestDeduplicationService:
    def setup_method(self) -> None:
        self.products = FakeProductRepository()
        self.promotions = FakePromotionRepository()
        self.svc = DeduplicationService(self.products, self.promotions)

    def test_find_existing_product_not_found(self) -> None:
        product = Product(title="New", store="store", product_url="https://new.com", hash="new-hash")
        assert self.svc.find_existing_product(product) is None

    def test_find_existing_product_by_hash(self) -> None:
        product = Product(title="Test", store="store", product_url="https://test.com", hash="abc123")
        self.products.save(product)
        found = self.svc.find_existing_product(product)
        assert found is not None
        assert found.title == "Test"

    def test_resolve_product_new(self) -> None:
        product = Product(title="New", store="store", product_url="https://new.com", hash="new-hash")
        result = self.svc.resolve_product(product)
        assert result.id is not None
        assert result.title == "New"

    def test_resolve_product_existing(self) -> None:
        product = Product(title="Existing", store="store", product_url="https://existing.com", hash="existing-hash")
        saved = self.products.save(product)
        new_product = Product(title="Existing", store="store", product_url="https://existing.com", hash="existing-hash")
        result = self.svc.resolve_product(new_product)
        assert result.id == saved.id

    def test_is_promotion_duplicate_false(self) -> None:
        promo = Promotion(product_id=1, source="test", promotion_url="https://test.com/deal", hash="promo-hash")
        assert not self.svc.is_promotion_duplicate(promo)

    def test_is_promotion_duplicate_true(self) -> None:
        promo = Promotion(product_id=1, source="test", promotion_url="https://test.com/deal", hash="promo-hash")
        self.promotions.save(promo)
        assert self.svc.is_promotion_duplicate(promo)

    def test_save_promotion(self) -> None:
        promo = Promotion(product_id=1, source="test", promotion_url="https://test.com/deal", hash="new-promo-hash")
        saved = self.svc.save_promotion(promo)
        assert saved.id is not None
        assert self.promotions.exists("new-promo-hash")
