"""Tests for affiliate providers."""

from app.affiliate.models.affiliate_link import LinkStatus
from app.affiliate.providers.amazon import AmazonProvider
from app.affiliate.providers.aliexpress import AliExpressProvider
from app.affiliate.providers.mercadolivre import MercadoLivreProvider
from app.affiliate.providers.shopee import ShopeeProvider
from app.domain.entities.product import Product


def _make_product(**overrides) -> Product:
    defaults = {
        "id": 1,
        "external_id": "ext-1",
        "title": "Test Product",
        "brand": "Brand",
        "category": "Category",
        "store": "Amazon",
        "product_url": "https://www.amazon.com.br/dp/B0TESTPROD",
        "image_url": "https://img.test/img.jpg",
        "hash": "abc123",
    }
    defaults.update(overrides)
    return Product(**defaults)


class TestAmazonProvider:
    def test_provider_name(self):
        provider = AmazonProvider(api_key="test-tag")
        assert provider.provider_name == "amazon"

    def test_generate_link_extracts_asin(self):
        provider = AmazonProvider(api_key="test-tag-20")
        product = _make_product(product_url="https://www.amazon.com.br/dp/B0TESTASIN")
        link = provider.generate_link(product)
        assert "B0TESTASIN" in link.affiliate_url
        assert "tag=test-tag-20" in link.affiliate_url
        assert link.provider == "amazon"
        assert link.status == LinkStatus.ACTIVE

    def test_generate_link_with_campaign(self):
        provider = AmazonProvider(api_key="test-tag-20")
        product = _make_product(product_url="https://www.amazon.com.br/dp/B0TESTASIN")
        link = provider.generate_link(product, campaign="bf2024")
        assert "tag=test-tag-20-bf2024" in link.affiliate_url

    def test_generate_link_no_asin_falls_back(self):
        provider = AmazonProvider(api_key="test-tag-20")
        product = _make_product(product_url="https://example.com/product")
        link = provider.generate_link(product)
        assert "tag=" in link.affiliate_url
        assert link.metadata["asin"] == ""

    def test_validate_credentials_with_key(self):
        provider = AmazonProvider(api_key="test-key")
        assert provider.validate_credentials() is True

    def test_validate_credentials_no_key(self):
        provider = AmazonProvider()
        assert provider.validate_credentials() is False

    def test_validate_credentials_with_config(self):
        provider = AmazonProvider(configuration={"tracking_tag": "my-tag"})
        assert provider.validate_credentials() is True

    def test_health(self):
        provider = AmazonProvider(api_key="test")
        health = provider.health()
        assert health["provider"] == "amazon"
        assert health["reachable"] is True
        assert health["credentials_valid"] is True


class TestShopeeProvider:
    def test_provider_name(self):
        provider = ShopeeProvider(api_key="aff-123")
        assert provider.provider_name == "shopee"

    def test_generate_link(self):
        provider = ShopeeProvider(api_key="aff-123")
        product = _make_product(product_url="https://shopee.com/product/123")
        link = provider.generate_link(product)
        assert "affiliate_id=aff-123" in link.affiliate_url
        assert link.provider == "shopee"

    def test_generate_link_with_campaign(self):
        provider = ShopeeProvider(api_key="aff-123")
        product = _make_product(product_url="https://shopee.com/product/123")
        link = provider.generate_link(product, campaign="summer")
        assert "utm_campaign=summer" in link.affiliate_url

    def test_validate_credentials(self):
        assert ShopeeProvider(api_key="key").validate_credentials() is True
        assert ShopeeProvider().validate_credentials() is False

    def test_health(self):
        provider = ShopeeProvider(api_key="key")
        assert provider.health()["reachable"] is True


class TestMercadoLivreProvider:
    def test_provider_name(self):
        provider = MercadoLivreProvider(api_key="ml-aff")
        assert provider.provider_name == "mercadolivre"

    def test_generate_link(self):
        provider = MercadoLivreProvider(api_key="ml-aff")
        product = _make_product(product_url="https://mercadolivre.com.br/item/123")
        link = provider.generate_link(product)
        assert "matt_tool=ml-aff" in link.affiliate_url
        assert link.provider == "mercadolivre"

    def test_validate_credentials(self):
        assert MercadoLivreProvider(api_key="key").validate_credentials() is True
        assert MercadoLivreProvider().validate_credentials() is False


class TestAliExpressProvider:
    def test_provider_name(self):
        provider = AliExpressProvider(api_key="ae-aff")
        assert provider.provider_name == "aliexpress"

    def test_generate_link(self):
        provider = AliExpressProvider(api_key="ae-aff")
        product = _make_product(product_url="https://aliexpress.com/item/123.html")
        link = provider.generate_link(product)
        assert "aff_id=ae-aff" in link.affiliate_url
        assert link.provider == "aliexpress"

    def test_validate_credentials(self):
        assert AliExpressProvider(api_key="key").validate_credentials() is True
        assert AliExpressProvider().validate_credentials() is False
