"""Tests for URL detection and link resolution."""

from app.affiliate.providers.url_detector import URLDetector
from app.affiliate.providers.link_resolver import LinkResolver


class TestURLDetector:
    def setup_method(self):
        self.detector = URLDetector()

    def test_detect_amazon_full_domain(self):
        assert self.detector.detect("https://www.amazon.com.br/dp/B0TEST") == "amazon"

    def test_detect_amazon_short_url(self):
        assert self.detector.detect("https://amzn.to/3abc123") == "amazon"

    def test_detect_amazon_com(self):
        assert self.detector.detect("https://www.amazon.com/dp/B0TEST") == "amazon"

    def test_detect_shopee_full_domain(self):
        assert self.detector.detect("https://www.shopee.com.br/product/123") == "shopee"

    def test_detect_shopee_short_url(self):
        assert self.detector.detect("https://s.shopee.com.br/abcdef") == "shopee"

    def test_detect_shopee_sg(self):
        assert self.detector.detect("https://shopee.sg/product/123") == "shopee"

    def test_detect_mercadolivre(self):
        assert self.detector.detect("https://www.mercadolivre.com.br/product/123") == "mercadolivre"

    def test_detect_meli_short_url(self):
        assert self.detector.detect("https://meli.la/abc123") == "mercadolivre"

    def test_detect_aliexpress(self):
        assert self.detector.detect("https://www.aliexpress.com/item/123.html") == "aliexpress"

    def test_detect_aliexpress_pt_subdomain(self):
        assert self.detector.detect("https://pt.aliexpress.com/item/123.html") == "aliexpress"

    def test_detect_unknown_url(self):
        assert self.detector.detect("https://www.google.com") is None

    def test_detect_empty_url(self):
        assert self.detector.detect("") is None

    def test_detect_none_url(self):
        assert self.detector.detect(None) is None

    def test_detect_product_alias(self):
        assert self.detector.detect_product("https://amazon.com.br/dp/B0TEST") == "amazon"

    def test_get_supported_providers(self):
        providers = self.detector.get_supported_providers()
        assert "amazon" in providers
        assert "shopee" in providers
        assert "mercadolivre" in providers
        assert "aliexpress" in providers

    def test_get_patterns(self):
        patterns = self.detector.get_patterns("amazon")
        assert len(patterns) > 0
        assert any("amazon" in p for p in patterns)

    def test_get_patterns_unknown(self):
        assert self.detector.get_patterns("unknown") == []


class TestLinkResolver:
    def setup_method(self):
        self.resolver = LinkResolver(timeout=5)

    def test_is_short_url_amzn(self):
        assert self.resolver.is_short_url("https://amzn.to/3abc123") is True

    def test_is_short_url_meli(self):
        assert self.resolver.is_short_url("https://meli.la/abc123") is True

    def test_is_short_url_shopee(self):
        assert self.resolver.is_short_url("https://s.shopee.com.br/abc") is True

    def test_is_not_short_url(self):
        assert self.resolver.is_short_url("https://www.amazon.com.br/dp/B0TEST") is False

    def test_resolve_non_short_url_returns_original(self):
        url = "https://www.amazon.com.br/dp/B0TEST"
        assert self.resolver.resolve(url) == url

    def test_resolve_empty_url(self):
        assert self.resolver.resolve("") == ""

    def test_resolve_with_redirect(self):
        # Test that resolve handles requests gracefully (may timeout in test)
        result = self.resolver.resolve("https://amzn.to/invalid12345")
        assert isinstance(result, str)
