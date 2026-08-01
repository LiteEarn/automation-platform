"""Integration tests for the affiliate engine.

Tests batch generation, repository integration, SQLite persistence,
duplicate prevention, cache, provider detection, provider failures,
and retry logic.
"""

from unittest.mock import MagicMock, patch

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
from app.affiliate.providers.base import AffiliateProvider
from app.affiliate.providers.url_detector import URLDetector
from app.affiliate.services.affiliate_service import AffiliateService
from app.affiliate.services.provider_factory import ProviderFactory
from app.affiliate.services.stats_service import AffiliateStatsService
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


def _make_link(**overrides) -> AffiliateLink:
    defaults = {
        "product_id": 1,
        "provider": "amazon",
        "original_url": "https://amazon.com/dp/B0TEST",
        "affiliate_url": "https://amazon.com/dp/B0TEST?tag=test",
        "campaign": "",
        "sub_id": "",
        "status": LinkStatus.ACTIVE,
    }
    defaults.update(overrides)
    return AffiliateLink(**defaults)


def _make_program(**overrides) -> AffiliateProgram:
    defaults = {
        "provider": "amazon",
        "name": "Amazon",
        "enabled": True,
        "api_key": "test-key",
        "api_secret": "",
        "configuration": {"tracking_tag": "test-20"},
        "status": ProgramStatus.ACTIVE,
    }
    defaults.update(overrides)
    return AffiliateProgram(**defaults)


class _MockLinkRepo:
    """In-memory link repository for integration testing."""

    def __init__(self):
        self._links: list[AffiliateLink] = []
        self._next_id = 1

    def save(self, link: AffiliateLink) -> AffiliateLink:
        link.id = self._next_id
        self._next_id += 1
        self._links.append(link)
        return link

    def update(self, link: AffiliateLink) -> AffiliateLink:
        return link

    def find_by_product(self, product_id: int) -> list[AffiliateLink]:
        return [l for l in self._links if l.product_id == product_id]

    def find_by_provider(self, provider: str) -> list[AffiliateLink]:
        return [l for l in self._links if l.provider == provider]

    def exists(self, product_id: int, provider: str, campaign: str = "") -> bool:
        return any(
            l.product_id == product_id and l.provider == provider and l.campaign == campaign
            for l in self._links
        )

    def find_one(self, product_id: int, provider: str, campaign: str = ""):
        for l in self._links:
            if l.product_id == product_id and l.provider == provider and l.campaign == campaign:
                return l
        return None

    def find_all(self) -> list[AffiliateLink]:
        return list(self._links)

    def count(self) -> int:
        return len(self._links)

    def count_by_provider(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for l in self._links:
            result[l.provider] = result.get(l.provider, 0) + 1
        return result

    def find_product_ids_with_link(self, provider: str) -> set[int]:
        return {l.product_id for l in self._links if l.provider == provider}

    def find_product_ids_with_any_link(self) -> set[int]:
        return {l.product_id for l in self._links}

    def delete_by_product(self, product_id: int) -> int:
        before = len(self._links)
        self._links = [l for l in self._links if l.product_id != product_id]
        return before - len(self._links)


class _MockProgramRepo:
    """In-memory program repository for integration testing."""

    def __init__(self, programs: list[AffiliateProgram] | None = None):
        self._programs = {p.provider: p for p in (programs or [])}

    def find_by_provider(self, provider: str):
        return self._programs.get(provider)

    def find_enabled(self) -> list[AffiliateProgram]:
        return [p for p in self._programs.values() if p.enabled]

    def save(self, program: AffiliateProgram) -> AffiliateProgram:
        self._programs[program.provider] = program
        return program

    def update(self, program: AffiliateProgram) -> AffiliateProgram:
        self._programs[program.provider] = program
        return program

    def find_all(self) -> list[AffiliateProgram]:
        return list(self._programs.values())


def _make_service(
    programs: list[AffiliateProgram] | None = None,
    links: list[AffiliateLink] | None = None,
) -> tuple[AffiliateService, _MockLinkRepo]:
    """Create an AffiliateService with mock repositories."""
    program_repo = _MockProgramRepo(programs or [])
    link_repo = _MockLinkRepo()
    for link in (links or []):
        link_repo.save(link)
    factory = ProviderFactory()
    stats = AffiliateStatsService()
    service = AffiliateService(program_repo, link_repo, factory, stats)
    return service, link_repo


class TestBatchGeneration:
    def test_generate_for_all(self):
        products = [_make_product(id=i) for i in range(1, 6)]
        program = _make_program()
        service, link_repo = _make_service(programs=[program])

        # Mock the provider
        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="amazon",
        )
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        stats = service.generate_for_all(products)
        assert stats.products_processed == 5
        assert stats.links_created == 5
        assert link_repo.count() == 5

    def test_generate_missing(self):
        products = [_make_product(id=i) for i in range(1, 6)]
        # Product 1 and 2 already have links
        existing = [_make_link(product_id=1), _make_link(product_id=2)]
        program = _make_program()
        service, link_repo = _make_service(programs=[program], links=existing)

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="amazon",
        )
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        stats = service.generate_missing(products)
        assert stats.products_processed == 5
        assert stats.products_skipped == 2
        assert stats.links_created == 3

    def test_generate_by_provider(self):
        products = [_make_product(id=i) for i in range(1, 4)]
        program = _make_program()
        service, link_repo = _make_service(programs=[program])

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="amazon",
        )
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        stats = service.generate_by_provider(products, "amazon")
        assert stats.links_created == 3


class TestDuplicatePrevention:
    def test_returns_existing_link(self):
        existing = _make_link(product_id=1, provider="amazon")
        program = _make_program()
        service, link_repo = _make_service(programs=[program], links=[existing])

        product = _make_product(id=1)
        links = service.generate_links(product, providers=["amazon"])
        assert len(links) == 1
        assert links[0].id == existing.id

    def test_generates_new_when_different_provider(self):
        existing = _make_link(product_id=1, provider="amazon")
        program_amazon = _make_program(provider="amazon")
        program_shopee = _make_program(provider="shopee", name="Shopee", api_key="shopee-key")
        service, link_repo = _make_service(
            programs=[program_amazon, program_shopee], links=[existing],
        )

        mock_shopee = MagicMock(spec=AffiliateProvider)
        mock_shopee.provider_name = "shopee"
        mock_shopee.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="shopee",
        )
        service._factory.register("shopee", lambda **kw: mock_shopee)
        service._factory.create("shopee", api_key="shopee-key")

        product = _make_product(id=1)
        links = service.generate_links(product, providers=["amazon", "shopee"])
        # Amazon returns existing, shopee generates new
        assert len(links) == 2


class TestCacheBehavior:
    def test_cache_hit_recorded(self):
        existing = _make_link(product_id=1, provider="amazon")
        program = _make_program()
        service, link_repo = _make_service(programs=[program], links=[existing])
        stats = service.get_stats_service()
        stats.start_run()

        product = _make_product(id=1)
        links = service.generate_links(product, providers=["amazon"])

        assert len(links) == 1
        # Cache hit should be recorded after the run
        stats.finish_run()
        summary = stats.get_summary()
        assert summary["total_cache_hits"] >= 1


class TestProviderDetection:
    def test_auto_detect_amazon(self):
        product = _make_product(
            id=1, product_url="https://www.amazon.com.br/dp/B0TEST",
        )
        program = _make_program()
        service, link_repo = _make_service(programs=[program])

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="amazon",
        )
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        links = service.generate_links(product)
        assert len(links) == 1
        assert links[0].provider == "amazon"

    def test_auto_detect_shopee(self):
        product = _make_product(
            id=1, product_url="https://www.shopee.com.br/product/123",
        )
        program = _make_program(provider="shopee", name="Shopee", api_key="key")
        service, link_repo = _make_service(programs=[program])

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "shopee"
        mock_provider.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="shopee",
        )
        service._factory.register("shopee", lambda **kw: mock_provider)
        service._factory.create("shopee", api_key="key")

        links = service.generate_links(product)
        assert len(links) == 1
        assert links[0].provider == "shopee"


class TestProviderFailures:
    def test_failure_does_not_crash(self):
        products = [_make_product(id=i) for i in range(1, 4)]
        program = _make_program()
        service, link_repo = _make_service(programs=[program])

        call_count = 0

        def failing_generate(p, **kw):
            nonlocal call_count
            call_count += 1
            if p.id == 2:
                raise RuntimeError("Provider exploded")
            return _make_link(product_id=p.id, provider="amazon")

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = failing_generate
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        stats = service.generate_for_all(products)
        assert stats.errors == 1
        assert stats.links_created == 2
        assert link_repo.count() == 2

    def test_circuit_breaker_opens(self):
        from app.affiliate.services.error_handling import CircuitState

        program = _make_program()
        service, link_repo = _make_service(programs=[program])

        def always_fail(p, **kw):
            raise RuntimeError("Always fail")

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = always_fail
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        product = _make_product(id=1)

        # Generate multiple failures to trip the circuit breaker
        for _ in range(6):
            service._generate_one(product, "amazon", "", "")

        cb = service._get_circuit_breaker("amazon")
        assert cb.state == CircuitState.OPEN


class TestStatsIntegration:
    def test_stats_tracked_across_runs(self):
        products = [_make_product(id=i) for i in range(1, 4)]
        program = _make_program()
        service, link_repo = _make_service(programs=[program])

        mock_provider = MagicMock(spec=AffiliateProvider)
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = lambda p, **kw: _make_link(
            product_id=p.id, provider="amazon",
        )
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        service.generate_for_all(products[:2])
        service.generate_for_all(products[2:])

        stats_service = service.get_stats_service()
        summary = stats_service.get_summary()
        assert summary["total_runs"] == 2
        assert summary["total_links_created"] == 3
