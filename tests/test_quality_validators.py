"""Tests for the quality validators."""

from datetime import datetime, timedelta, timezone

import pytest
from requests.exceptions import ConnectionError

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion, PromotionStatus
from app.quality.validators import (
    AffiliateEligibilityValidator,
    CanonicalUrlValidator,
    CategoryValidator,
    DuplicateValidator,
    ImageValidator,
    PriceValidator,
    ProductTitleValidator,
    PromotionValidator,
    StoreValidator,
)


def _make_product(**overrides) -> Product:
    defaults = {
        "id": 1,
        "title": "Smartphone X 128GB Android 13 Tela 6.5",
        "brand": "Brand",
        "category": "Smartphones",
        "store": "amazon",
        "product_url": "https://www.amazon.com.br/dp/B0TEST",
        "store_url": "https://www.amazon.com.br/dp/B0TEST",
        "image_url": "https://img.example.com/photo.jpg",
        "hash": "abc123",
    }
    defaults.update(overrides)
    return Product(**defaults)


def _make_promotion(**overrides) -> Promotion:
    defaults = {
        "id": 1,
        "product_id": 1,
        "source": "promobit",
        "promotion_url": "https://promobit.com/ofertas/1",
        "current_price": 1500.0,
        "original_price": 2000.0,
        "discount_percentage": 25.0,
        "currency": "BRL",
        "status": PromotionStatus.ACTIVE,
        "hash": "promo1",
    }
    defaults.update(overrides)
    return Promotion(**defaults)


class TestCanonicalUrlValidator:
    def test_valid_store_url(self) -> None:
        result = CanonicalUrlValidator().validate(_make_product())
        assert result.score == 100
        assert result.passed

    def test_missing_store_url(self) -> None:
        result = CanonicalUrlValidator().validate(_make_product(product_url="", store_url=""))
        assert result.score == 0
        assert not result.passed

    def test_aggregator_url(self) -> None:
        result = CanonicalUrlValidator().validate(
            _make_product(store_url="https://promobit.com.br/ofertas/x")
        )
        assert result.score == 0
        assert not result.passed
        assert "aggregator" in result.message

    def test_shortener_url(self) -> None:
        result = CanonicalUrlValidator().validate(
            _make_product(store_url="https://amzn.to/xyz")
        )
        assert result.score == 0
        assert not result.passed

    def test_not_http_url(self) -> None:
        result = CanonicalUrlValidator().validate(
            _make_product(store_url="ftp://example.com/file")
        )
        assert result.score == 0
        assert not result.passed


class TestProductTitleValidator:
    def test_valid_title(self) -> None:
        result = ProductTitleValidator().validate(_make_product())
        assert result.score == 100
        assert result.passed

    def test_empty_title(self) -> None:
        result = ProductTitleValidator().validate(_make_product(title=""))
        assert result.score == 0
        assert not result.passed

    def test_title_with_html(self) -> None:
        result = ProductTitleValidator().validate(
            _make_product(title="<b>Product</b> with markup")
        )
        assert result.score == 0
        assert not result.passed

    def test_short_title(self) -> None:
        result = ProductTitleValidator().validate(_make_product(title="Geladeira"))
        assert result.score < 50
        assert not result.passed

    def test_long_title_warning(self) -> None:
        result = ProductTitleValidator().validate(_make_product(title="X" * 150))
        assert result.passed
        assert result.warnings

    def test_placeholder_warning(self) -> None:
        result = ProductTitleValidator().validate(_make_product(title="Produto Teste genérico"))
        assert result.passed
        assert any("placeholder" in w for w in result.warnings)

    def test_duplicated_spaces_warning(self) -> None:
        result = ProductTitleValidator().validate(_make_product(title="Produto  com  espaços"))
        assert result.passed
        assert any("spaces" in w for w in result.warnings)


class TestPriceValidator:
    def test_valid_prices(self) -> None:
        result = PriceValidator().validate(_make_product(), _make_promotion())
        assert result.score == 100
        assert result.passed

    def test_no_promotion_not_applicable(self) -> None:
        result = PriceValidator().validate(_make_product(), None)
        assert not result.applicable

    def test_missing_current_price(self) -> None:
        result = PriceValidator().validate(
            _make_product(), _make_promotion(current_price=None)
        )
        assert result.score == 0
        assert not result.passed

    def test_zero_current_price(self) -> None:
        result = PriceValidator().validate(
            _make_product(), _make_promotion(current_price=0)
        )
        assert result.score == 0
        assert not result.passed

    def test_original_lower_than_current(self) -> None:
        result = PriceValidator().validate(
            _make_product(),
            _make_promotion(current_price=2000.0, original_price=1000.0),
        )
        assert result.score < 50
        assert not result.passed

    def test_discount_exceeds_95(self) -> None:
        result = PriceValidator().validate(
            _make_product(), _make_promotion(discount_percentage=97)
        )
        assert result.score < 50
        assert not result.passed

    def test_unknown_currency_warning(self) -> None:
        result = PriceValidator().validate(
            _make_product(), _make_promotion(currency="XYZ")
        )
        assert result.passed
        assert result.warnings


class TestImageValidator:
    def test_valid_https_reachable(self) -> None:
        class _Fake:
            @staticmethod
            def head(url, timeout=None, allow_redirects=None):
                return type("R", (), {"status_code": 200})()

        result = ImageValidator(session=_Fake()).validate(_make_product())
        assert result.score == 100
        assert result.passed

    def test_missing_image(self) -> None:
        result = ImageValidator(check_reachable=False).validate(
            _make_product(image_url="")
        )
        assert result.score == 0
        assert not result.passed

    def test_not_http_url(self) -> None:
        result = ImageValidator(check_reachable=False).validate(
            _make_product(image_url="data:image/png;base64,xxx")
        )
        assert result.score == 0

    def test_http_warning(self) -> None:
        result = ImageValidator(check_reachable=False).validate(
            _make_product(image_url="http://img.example.com/x.jpg")
        )
        assert result.passed
        assert result.warnings

    def test_not_reachable(self) -> None:
        class _Fake:
            @staticmethod
            def head(url, timeout=None, allow_redirects=None):
                return type("R", (), {"status_code": 500})()

        result = ImageValidator(session=_Fake()).validate(_make_product())
        assert result.passed
        assert result.score < 100

    def test_network_error_degrades(self) -> None:
        class _Fake:
            @staticmethod
            def head(url, timeout=None, allow_redirects=None):
                raise ConnectionError("down")

        result = ImageValidator(session=_Fake()).validate(_make_product())
        assert result.passed
        assert result.score == 90

    def test_no_reachability_check(self) -> None:
        result = ImageValidator(check_reachable=False).validate(_make_product())
        assert result.score == 100


class TestStoreValidator:
    def test_known_store(self) -> None:
        result = StoreValidator().validate(_make_product())
        assert result.score == 100
        assert result.passed

    def test_missing_store(self) -> None:
        result = StoreValidator().validate(_make_product(store=""))
        assert result.score == 0
        assert not result.passed

    def test_unknown_store_warning(self) -> None:
        result = StoreValidator().validate(_make_product(store="Loja Estranha"))
        assert result.passed
        assert result.score < 100
        assert result.warnings


class TestCategoryValidator:
    def test_meaningful_category(self) -> None:
        result = CategoryValidator().validate(_make_product())
        assert result.score == 100

    def test_missing_category(self) -> None:
        result = CategoryValidator().validate(_make_product(category=""))
        assert result.score == 0
        assert not result.passed

    def test_generic_category(self) -> None:
        result = CategoryValidator().validate(_make_product(category="Outros"))
        assert result.passed
        assert result.score < 100

    def test_short_category(self) -> None:
        result = CategoryValidator().validate(_make_product(category="ab"))
        assert result.score < 50


class TestPromotionValidator:
    def test_valid_promotion(self) -> None:
        result = PromotionValidator().validate(_make_product(), _make_promotion())
        assert result.score == 100
        assert result.passed

    def test_no_promotion_not_applicable(self) -> None:
        result = PromotionValidator().validate(_make_product(), None)
        assert not result.applicable

    def test_empty_url(self) -> None:
        result = PromotionValidator().validate(
            _make_product(), _make_promotion(promotion_url="")
        )
        assert result.score == 0

    def test_expired_promotion(self) -> None:
        result = PromotionValidator().validate(
            _make_product(), _make_promotion(status=PromotionStatus.EXPIRED)
        )
        assert result.score == 0

    def test_non_active_status_warning(self) -> None:
        result = PromotionValidator().validate(
            _make_product(), _make_promotion(status=PromotionStatus.UNKNOWN)
        )
        assert result.passed
        assert result.score < 100

    def test_future_posted_at_warning(self) -> None:
        future = datetime.now(timezone.utc) + timedelta(days=1)
        result = PromotionValidator().validate(
            _make_product(), _make_promotion(posted_at=future)
        )
        assert result.passed
        assert result.warnings


class _FakeProductRepo:
    def __init__(self, products: list[Product] | None = None) -> None:
        self._by_hash = {p.hash: p for p in (products or [])}

    def find_by_hash(self, hash_value: str) -> Product | None:
        return self._by_hash.get(hash_value)


class _FakePromotionRepo:
    def __init__(self, hashes: set[str] | None = None) -> None:
        self._hashes = set(hashes or [])

    def exists(self, hash_value: str) -> bool:
        return hash_value in self._hashes


class TestDuplicateValidator:
    def test_no_duplicate(self) -> None:
        repo = _FakeProductRepo()
        result = DuplicateValidator(product_repo=repo).validate(_make_product())
        assert result.score == 100
        assert result.passed

    def test_no_repos_degrades(self) -> None:
        result = DuplicateValidator().validate(_make_product())
        assert result.passed
        assert result.score < 100
        assert result.warnings

    def test_duplicate_product_unsaved(self) -> None:
        existing = _make_product(id=2, hash="abc123")
        repo = _FakeProductRepo([existing])
        new_product = _make_product(id=None, hash="abc123")
        result = DuplicateValidator(product_repo=repo).validate(new_product)
        assert result.score == 0
        assert not result.passed

    def test_same_record_not_duplicate(self) -> None:
        product = _make_product(id=1, hash="abc123")
        repo = _FakeProductRepo([product])
        result = DuplicateValidator(product_repo=repo).validate(product)
        assert result.passed
        assert result.score == 100

    def test_duplicate_promotion(self) -> None:
        promo = _make_promotion(id=None, hash="promo1")
        result = DuplicateValidator(promotion_repo=_FakePromotionRepo({"promo1"})).validate(
            _make_product(), promo
        )
        assert result.score == 0
        assert not result.passed

    def test_missing_hash_warning(self) -> None:
        repo = _FakeProductRepo()
        result = DuplicateValidator(product_repo=repo).validate(_make_product(hash=""))
        assert result.passed
        assert result.score < 100


class TestAffiliateEligibilityValidator:
    def test_eligible_amazon(self) -> None:
        result = AffiliateEligibilityValidator().validate(_make_product())
        assert result.score == 100
        assert result.passed

    def test_no_store_url(self) -> None:
        result = AffiliateEligibilityValidator().validate(
            _make_product(product_url="", store_url="")
        )
        assert result.score == 0
        assert not result.passed

    def test_aggregator_not_eligible(self) -> None:
        result = AffiliateEligibilityValidator().validate(
            _make_product(store_url="https://gatry.com/ofertas/x")
        )
        assert result.score == 0

    def test_shortener_warning(self) -> None:
        result = AffiliateEligibilityValidator().validate(
            _make_product(store_url="https://bit.ly/xyz")
        )
        assert result.passed
        assert result.score < 100
        assert result.warnings

    def test_unknown_store_warning(self) -> None:
        result = AffiliateEligibilityValidator().validate(
            _make_product(store_url="https://lojadesconhecida.com.br/x")
        )
        assert result.passed
        assert result.score < 100


def test_validators_are_independent() -> None:
    """Each validator is a distinct class and can be built standalone."""
    validators = [
        CanonicalUrlValidator(),
        ProductTitleValidator(),
        PriceValidator(),
        ImageValidator(check_reachable=False),
        StoreValidator(),
        CategoryValidator(),
        PromotionValidator(),
        DuplicateValidator(),
        AffiliateEligibilityValidator(),
    ]
    names = {v.name for v in validators}
    assert len(names) == len(validators)
