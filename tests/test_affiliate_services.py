"""Tests for ProviderFactory and AffiliateService."""

from unittest.mock import MagicMock

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
from app.affiliate.providers.base import AffiliateProvider
from app.affiliate.services.affiliate_service import AffiliateService
from app.affiliate.services.provider_factory import ProviderFactory, build_default_factory
from app.domain.entities.product import Product


def _make_product(**overrides) -> Product:
    defaults = {
        "id": 42,
        "external_id": "ext-42",
        "title": "Test Product",
        "brand": "Brand",
        "category": "Category",
        "store": "Amazon",
        "product_url": "https://amazon.com/dp/B0TEST",
        "image_url": "https://img.test/img.jpg",
        "hash": "hash42",
    }
    defaults.update(overrides)
    return Product(**defaults)


def _make_link(**overrides) -> AffiliateLink:
    defaults = {
        "product_id": 42,
        "provider": "amazon",
        "original_url": "https://amazon.com/dp/B0TEST",
        "affiliate_url": "https://amazon.com/dp/B0TEST?tag=test",
        "campaign": "",
        "sub_id": "",
        "status": LinkStatus.ACTIVE,
    }
    defaults.update(overrides)
    return AffiliateLink(**defaults)


class TestProviderFactory:
    def test_register_and_get_available(self):
        factory = ProviderFactory()
        assert factory.get_available() == []

    def test_register_provider(self):
        class DummyProvider(AffiliateProvider):
            @property
            def provider_name(self): return "dummy"
            def generate_link(self, product, campaign="", sub_id=""): pass
            def validate_credentials(self): return True
            def health(self): return {"provider": "dummy"}

        factory = ProviderFactory()
        factory.register("dummy", DummyProvider)
        assert "dummy" in factory.get_available()

    def test_create_provider(self):
        class DummyProvider(AffiliateProvider):
            def __init__(self, api_key=""):
                self._key = api_key
            @property
            def provider_name(self): return "dummy"
            def generate_link(self, product, campaign="", sub_id=""): pass
            def validate_credentials(self): return bool(self._key)
            def health(self): return {}

        factory = ProviderFactory()
        factory.register("dummy", DummyProvider)
        instance = factory.create("dummy", api_key="test")
        assert isinstance(instance, DummyProvider)
        assert instance._key == "test"

    def test_create_caches_instance(self):
        class DummyProvider(AffiliateProvider):
            @property
            def provider_name(self): return "dummy"
            def generate_link(self, product, campaign="", sub_id=""): pass
            def validate_credentials(self): return True
            def health(self): return {}

        factory = ProviderFactory()
        factory.register("dummy", DummyProvider)
        first = factory.create("dummy")
        second = factory.create("dummy")
        assert first is second

    def test_create_unknown_raises(self):
        factory = ProviderFactory()
        try:
            factory.create("nonexistent")
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "nonexistent" in str(e)


class TestBuildDefaultFactory:
    def test_all_providers_registered(self):
        factory = build_default_factory()
        available = factory.get_available()
        assert "amazon" in available
        assert "shopee" in available
        assert "mercadolivre" in available
        assert "aliexpress" in available


class TestAffiliateService:
    def _make_service(self, programs=None, existing_links=None):
        program_repo = MagicMock()
        link_repo = MagicMock()
        factory = ProviderFactory()

        programs = programs or []
        program_repo.find_enabled.return_value = [p for p in programs if p.enabled]
        program_repo.find_all.return_value = programs
        program_repo.find_by_provider.side_effect = lambda name: next(
            (p for p in programs if p.provider == name), None
        )

        existing_links = existing_links or []
        link_repo.find_one.side_effect = lambda pid, prov, camp="": next(
            (l for l in existing_links if l.product_id == pid and l.provider == prov and l.campaign == camp),
            None,
        )
        link_repo.count.return_value = len(existing_links)
        link_repo.count_by_provider.return_value = {}
        link_repo.find_by_product.return_value = []
        link_repo.find_all.return_value = existing_links

        return AffiliateService(program_repo, link_repo, factory), link_repo

    def test_generate_links_no_providers(self):
        service, _ = self._make_service(programs=[])
        product = _make_product()
        links = service.generate_links(product)
        assert links == []

    def test_generate_links_uses_enabled_programs(self):
        program = AffiliateProgram(provider="amazon", name="Amazon", enabled=True, api_key="key")
        service, link_repo = self._make_service(programs=[program])

        # Mock provider
        mock_provider = MagicMock()
        mock_provider.generate_link.return_value = _make_link()
        service._factory._registry["amazon"] = MagicMock(return_value=mock_provider)
        service._factory._instances["amazon"] = mock_provider

        # Mock link_repo.save to return an AffiliateLink
        saved_link = _make_link()
        link_repo.save.return_value = saved_link

        product = _make_product()
        links = service.generate_links(product)
        assert len(links) == 1
        assert links[0].provider == "amazon"
        assert links[0] is saved_link

    def test_generate_links_skips_existing(self):
        existing = _make_link()
        service, _ = self._make_service(existing_links=[existing])

        product = _make_product()
        links = service.generate_links(product, providers=["amazon"])
        assert len(links) == 1
        assert links[0] is existing

    def test_get_stats(self):
        service, _ = self._make_service()
        stats = service.get_stats()
        assert "total_links" in stats
        assert "links_by_provider" in stats
        assert "total_programs" in stats
        assert "enabled_programs" in stats
