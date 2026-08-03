"""Tests for the canonical URL resolution pipeline (STORY-003).

Covers the CanonicalUrlResolver, the updated collection pipeline
(originalUrl / storeUrl persistence), the affiliate engine's exclusive
use of the canonical store URL, and the validation guard against
aggregator URLs.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from app.collectors.base import BaseCollector, RawPromotion
from app.core.config import AppConfig
from app.persistence.database import reset_engine
from app.persistence.models import Base
from app.persistence.repositories import (
    SQLAlchemyProductRepository,
    SQLAlchemyPromotionRepository,
)
from app.services.canonical_url_resolver import CanonicalUrlResolver, ResolutionResult
from app.services.collector_service import CollectorService


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------


class FakeResponse:
    """Minimal requests.Response stand-in."""

    def __init__(self, status_code: int = 200, headers: dict | None = None, url: str = "") -> None:
        self.status_code = status_code
        self.headers = headers or {}
        self.url = url


class FakeSession:
    """Minimal requests.Session stand-in driven by a handler(url, method)."""

    def __init__(self, handler):
        self._handler = handler
        self.headers = {}
        self.head_calls = 0
        self.get_calls = 0

    def head(self, url, **kwargs):  # noqa: ANN001
        self.head_calls += 1
        return self._handler("head", url)

    def get(self, url, **kwargs):  # noqa: ANN001
        self.get_calls += 1
        return self._handler("get", url)


def _ok(url: str) -> FakeResponse:
    return FakeResponse(200, url=url)


# ---------------------------------------------------------------------------
# CanonicalUrlResolver
# ---------------------------------------------------------------------------


class TestCanonicalUrlResolver:
    def test_resolve_direct_store_url(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)))

        result = resolver.resolve(
            "https://www.amazon.com.br/dp/B0TESTPROD?utm_source=x&fbclid=y"
        )

        assert result.ok
        assert result.is_canonical
        assert result.resolved_url == "https://www.amazon.com.br/dp/B0TESTPROD"
        assert result.redirect_count == 0
        assert result.domain == "amazon.com.br"

    def test_resolve_single_redirect(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            if url == "https://promobit.com.br/oferta/123":
                return FakeResponse(302, {"Location": "https://www.amazon.com.br/dp/B0TEST"}, url=url)
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler))
        result = resolver.resolve("https://promobit.com.br/oferta/123")

        assert result.ok
        assert result.resolved_url == "https://www.amazon.com.br/dp/B0TEST"
        assert result.redirect_count == 1

    def test_resolve_multiple_redirects(self) -> None:
        chain = {
            "https://bit.ly/abc": "https://t.co/x",
            "https://t.co/x": "https://meli.la/xyz",
            "https://meli.la/xyz": "https://www.mercadolivre.com.br/MLA-123",
        }

        def handler(method: str, url: str) -> FakeResponse:
            if url in chain:
                return FakeResponse(302, {"Location": chain[url]}, url=url)
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler))
        result = resolver.resolve("https://bit.ly/abc")

        assert result.ok
        assert result.resolved_url == "https://www.mercadolivre.com.br/MLA-123"
        assert result.redirect_count == 3

    def test_resolve_short_url(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            if url == "https://bit.ly/xyz":
                return FakeResponse(301, {"Location": "https://www.shopee.com.br/product/123"}, url=url)
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler))
        result = resolver.resolve("https://bit.ly/xyz")

        assert result.ok
        assert result.resolved_url == "https://www.shopee.com.br/product/123"

    def test_resolve_timeout_marks_pending(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            raise requests.exceptions.Timeout("timed out")

        resolver = CanonicalUrlResolver(session=FakeSession(handler), max_retries=0)
        result = resolver.resolve("https://bit.ly/abc")

        assert not result.ok
        assert not result.is_canonical
        assert "timed out" in result.error

    def test_resolve_timeout_keeps_existing_store_url(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            raise requests.exceptions.Timeout("timed out")

        resolver = CanonicalUrlResolver(session=FakeSession(handler), max_retries=0)
        result = resolver.resolve("https://www.amazon.com.br/dp/B0TEST")

        # A real store URL must not be flapped into pending on a transient
        # network failure.
        assert result.ok
        assert result.resolved_url == "https://www.amazon.com.br/dp/B0TEST"

    def test_resolve_invalid_url(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)))

        assert not resolver.resolve("").ok
        assert not resolver.resolve("not a url").ok
        assert not resolver.resolve("ftp://example.com/file").ok

    def test_resolve_removes_tracking_params(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)))

        result = resolver.resolve(
            "https://www.mercadolivre.com.br/MLA-1"
            "?utm_source=x&utm_campaign=y&gclid=z&tag=af&ref=a"
        )

        assert result.ok
        assert result.resolved_url == "https://www.mercadolivre.com.br/MLA-1"

    def test_resolve_keeps_necessary_params(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)))

        result = resolver.resolve("https://www.mercadolivre.com.br/MLA-1?keyword=foo")

        assert result.ok
        assert "keyword=foo" in result.resolved_url

    def test_resolve_aggregator_destination_rejected(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            if url == "https://pelando.com.br/sale/1":
                return FakeResponse(302, {"Location": "https://promobit.com.br/ofertas/1"}, url=url)
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler))
        result = resolver.resolve("https://pelando.com.br/sale/1")

        assert not result.ok
        assert "aggregator" in result.error

    def test_store_url_redirecting_to_aggregator_rejected(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            if url == "https://www.shopee.com.br/product/1":
                return FakeResponse(302, {"Location": "https://gatry.com/deal/1"}, url=url)
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler))
        result = resolver.resolve("https://www.shopee.com.br/product/1")

        assert not result.ok
        assert "aggregator" in result.error

    def test_too_many_redirects(self) -> None:
        state = {"n": 0}

        def handler(method: str, url: str) -> FakeResponse:
            state["n"] += 1
            return FakeResponse(302, {"Location": f"https://www.amazon.com.br/next-{state['n']}"}, url=url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler), max_redirects=3)
        result = resolver.resolve("https://www.amazon.com.br/start")

        assert not result.ok
        assert "maximum redirects" in result.error

    @pytest.mark.parametrize(
        "url",
        [
            "https://www.amazon.com.br/dp/B0TEST",
            "https://www.shopee.com.br/product/123",
            "https://www.mercadolivre.com.br/MLA-123",
            "https://www.aliexpress.com/item/123.html",
        ],
    )
    def test_supported_provider_domains_are_canonical(self, url: str) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)))
        assert resolver.resolve(url).ok


# ---------------------------------------------------------------------------
# Collection pipeline persistence
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _setup_db(tmp_path: Path) -> None:  # type: ignore[misc]
    """Create a fresh in-memory SQLite database for each test."""
    reset_engine()
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite:///:memory:", echo=False, future=True)
    Base.metadata.create_all(bind=engine)

    import app.persistence.database as db_mod

    db_mod._engine = engine  # type: ignore[attr-defined]
    db_mod._SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)  # type: ignore[attr-defined]

    yield

    engine.dispose()
    reset_engine()


class FakeCollector(BaseCollector):
    def __init__(self, raw_items: list[RawPromotion]) -> None:
        super().__init__(name="fake")
        self._items = raw_items

    def collect(self) -> list[RawPromotion]:
        return self._items


def _make_service(resolver):
    config = AppConfig()
    config.collectors.promobit = False
    config.collectors.pelando = False
    config.collectors.gatry = False

    service = CollectorService(
        config,
        SQLAlchemyProductRepository(),
        SQLAlchemyPromotionRepository(),
        resolver=resolver,
    )
    return service


class TestCollectionPipeline:
    def test_resolved_product_persists_original_and_store_url(self) -> None:
        raw = RawPromotion(
            source="promobit",
            title="iPhone 15",
            product_url="https://promobit.com.br/ofertas/iphone",
            promotion_url="https://promobit.com.br/ofertas/iphone",
            store="Amazon",
        )
        resolver = MagicMock(spec=CanonicalUrlResolver)
        resolver.resolve.return_value = ResolutionResult(
            original_url="https://promobit.com.br/ofertas/iphone",
            resolved_url="https://www.amazon.com.br/dp/B0TEST",
            redirect_count=1,
            elapsed_ms=1.0,
            is_canonical=True,
        )

        service = _make_service(resolver)
        service._collectors = [FakeCollector([raw])]
        stats = service.run()

        assert stats.total_products_created == 1
        assert stats.total_new_promotions == 1

        product = service._product_repo.find_all()[0]
        assert product.original_url == "https://promobit.com.br/ofertas/iphone"
        assert product.store_url == "https://www.amazon.com.br/dp/B0TEST"
        assert product.product_url == "https://www.amazon.com.br/dp/B0TEST"
        assert product.resolution_status == "resolved"
        assert stats.collector_stats[0].pending_resolutions == 0

    def test_failed_resolution_persists_pending_product(self) -> None:
        raw = RawPromotion(
            source="gatry",
            title="Smart TV",
            product_url="https://gatry.com/deal/99",
            promotion_url="https://gatry.com/deal/99",
            store="Mercado Livre",
        )
        resolver = MagicMock(spec=CanonicalUrlResolver)
        resolver.resolve.return_value = ResolutionResult(
            original_url="https://gatry.com/deal/99",
            resolved_url="",
            redirect_count=0,
            elapsed_ms=1.0,
            is_canonical=False,
            error="request timed out",
        )

        service = _make_service(resolver)
        service._collectors = [FakeCollector([raw])]
        stats = service.run()

        assert stats.total_products_created == 1
        assert stats.collector_stats[0].pending_resolutions == 1

        product = service._product_repo.find_all()[0]
        assert product.original_url == "https://gatry.com/deal/99"
        assert product.store_url == ""
        assert product.product_url == ""
        assert product.resolution_status == "pending"

    def test_pending_product_deduplicated_on_second_run(self) -> None:
        raw = RawPromotion(
            source="gatry",
            title="Smart TV",
            product_url="https://gatry.com/deal/99",
            promotion_url="https://gatry.com/deal/99",
            store="Mercado Livre",
        )
        resolver = MagicMock(spec=CanonicalUrlResolver)
        resolver.resolve.return_value = ResolutionResult(
            original_url="https://gatry.com/deal/99",
            resolved_url="",
            redirect_count=0,
            elapsed_ms=1.0,
            is_canonical=False,
            error="request timed out",
        )

        service = _make_service(resolver)
        service._collectors = [FakeCollector([raw])]
        service.run()
        service.run()

        assert service._product_repo.count() == 1


# ---------------------------------------------------------------------------
# Affiliate engine uses storeUrl exclusively
# ---------------------------------------------------------------------------


class _MockLinkRepo:
    def __init__(self):
        self._links = []
        self._next_id = 1

    def save(self, link):
        link.id = self._next_id
        self._next_id += 1
        self._links.append(link)
        return link

    def find_one(self, product_id, provider, campaign=""):
        return None

    def find_by_product(self, product_id):
        return [l for l in self._links if l.product_id == product_id]

    def find_all(self):
        return list(self._links)

    def count(self):
        return len(self._links)

    def count_by_provider(self):
        return {}


class _MockProgramRepo:
    def __init__(self, programs=None):
        self._programs = {p.provider: p for p in (programs or [])}

    def find_by_provider(self, provider):
        return self._programs.get(provider)

    def find_enabled(self):
        return [p for p in self._programs.values() if p.enabled]

    def find_all(self):
        return list(self._programs.values())


class TestAffiliateEngine:
    def test_provider_receives_store_url_not_original_url(self) -> None:
        from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
        from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
        from app.affiliate.services.affiliate_service import AffiliateService
        from app.affiliate.services.provider_factory import ProviderFactory
        from app.domain.entities.product import Product

        product = Product(
            id=1,
            title="Test",
            store="Amazon",
            product_url="https://www.amazon.com.br/dp/B0STORE",
            original_url="https://promobit.com.br/ofertas/iphone",
            store_url="https://www.amazon.com.br/dp/B0STORE",
            hash="h",
        )
        program = AffiliateProgram(
            provider="amazon", name="Amazon", enabled=True, api_key="key",
            configuration={"tracking_tag": "tag-20"}, status=ProgramStatus.ACTIVE,
        )

        service = AffiliateService(_MockProgramRepo([program]), _MockLinkRepo(), ProviderFactory())

        received = {}

        def gen(p, campaign="", sub_id=""):
            received["product_url"] = p.product_url
            received["store_url"] = p.store_url
            received["original_url"] = p.original_url
            return AffiliateLink(
                product_id=p.id, provider="amazon",
                original_url=p.product_url,
                affiliate_url="https://www.amazon.com.br/dp/B0STORE?tag=tag-20",
                status=LinkStatus.ACTIVE,
            )

        mock_provider = MagicMock()
        mock_provider.provider_name = "amazon"
        mock_provider.generate_link.side_effect = gen
        service._factory.register("amazon", lambda **kw: mock_provider)
        service._factory.create("amazon")

        service.generate_links(product, providers=["amazon"])

        assert received["product_url"] == "https://www.amazon.com.br/dp/B0STORE"
        assert received["store_url"] == "https://www.amazon.com.br/dp/B0STORE"
        assert received["original_url"] == "https://promobit.com.br/ofertas/iphone"
        assert received["product_url"] == received["store_url"]
        assert received["product_url"] != received["original_url"]

    def test_affiliate_detects_provider_from_store_url(self) -> None:
        from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
        from app.affiliate.services.affiliate_service import AffiliateService
        from app.affiliate.services.provider_factory import ProviderFactory
        from app.domain.entities.product import Product

        product = Product(
            id=2,
            title="Test",
            store="Amazon",
            product_url="https://www.amazon.com.br/dp/B0STORE",
            original_url="https://promobit.com.br/ofertas/iphone",
            store_url="https://www.amazon.com.br/dp/B0STORE",
            hash="h2",
        )
        program = AffiliateProgram(
            provider="amazon", name="Amazon", enabled=True, api_key="key",
            configuration={"tracking_tag": "tag-20"}, status=ProgramStatus.ACTIVE,
        )

        service = AffiliateService(_MockProgramRepo([program]), _MockLinkRepo(), ProviderFactory())
        providers = service._detect_providers(product.store_url)
        assert providers == ["amazon"]

    def test_pending_product_skipped(self) -> None:
        from app.affiliate.services.affiliate_service import AffiliateService
        from app.affiliate.services.provider_factory import ProviderFactory
        from app.domain.entities.product import Product

        product = Product(
            id=3,
            title="Pending",
            store="Amazon",
            product_url="",
            original_url="https://promobit.com.br/ofertas/pending",
            store_url="",
            resolution_status="pending",
            hash="h3",
        )

        service = AffiliateService(_MockProgramRepo([]), _MockLinkRepo(), ProviderFactory())
        links = service.generate_links(product)
        assert links == []

    def test_legacy_aggregator_store_url_skipped(self) -> None:
        from app.affiliate.services.affiliate_service import AffiliateService
        from app.affiliate.services.provider_factory import ProviderFactory
        from app.domain.entities.product import Product

        # Legacy product whose canonical store URL still points at an
        # aggregator (backfilled from product_url). The engine must not
        # generate links from it.
        product = Product(
            id=4,
            title="Legacy",
            store="Amazon",
            product_url="https://promobit.com.br/ofertas/legacy",
            original_url="https://promobit.com.br/ofertas/legacy",
            store_url="https://promobit.com.br/ofertas/legacy",
            resolution_status="resolved",
            hash="h4",
        )

        service = AffiliateService(_MockProgramRepo([]), _MockLinkRepo(), ProviderFactory())
        links = service.generate_links(product)
        assert links == []


# ---------------------------------------------------------------------------
# Validation operates on the canonical URL
# ---------------------------------------------------------------------------


class TestValidationAggregatorGuard:
    def test_validation_rejects_aggregator_original_url(self) -> None:
        from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
        from app.affiliate.services.validation_service import ValidationService

        link = AffiliateLink(
            product_id=1,
            provider="amazon",
            original_url="https://promobit.com.br/ofertas/x",
            affiliate_url="https://www.amazon.com.br/dp/B0TEST?tag=t",
            status=LinkStatus.ACTIVE,
        )
        service = ValidationService()
        result = service.validate_link(link)

        assert result.error == "Aggregator URL (not canonical store URL)"
        assert not result.is_valid
        assert result.is_broken

    @patch("app.affiliate.services.validation_service.requests.head")
    def test_validation_proceeds_with_canonical_url(self, mock_head) -> None:
        from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
        from app.affiliate.services.validation_service import ValidationService

        mock_head.return_value = MagicMock(
            status_code=200,
            url="https://www.amazon.com.br/dp/B0TEST?tag=t",
            history=[MagicMock()],
        )
        link = AffiliateLink(
            product_id=1,
            provider="amazon",
            original_url="https://www.amazon.com.br/dp/B0TEST",
            affiliate_url="https://www.amazon.com.br/dp/B0TEST?tag=t",
            status=LinkStatus.ACTIVE,
        )
        service = ValidationService()
        result = service.validate_link(link)

        assert result.is_valid
        assert result.param_present
        assert mock_head.call_count == 1


# ---------------------------------------------------------------------------
# Product entity
# ---------------------------------------------------------------------------


class TestProductModel:
    def test_store_url_defaults_to_product_url(self) -> None:
        from app.domain.entities.product import Product

        product = Product(title="T", store="s", product_url="https://a.com/x")
        assert product.store_url == "https://a.com/x"
        assert product.original_url == ""
        assert product.resolution_status == "resolved"


# ---------------------------------------------------------------------------
# TTL cache
# ---------------------------------------------------------------------------


class TestResolverCache:
    def test_cache_avoids_second_resolution(self) -> None:
        state = {"head_calls": 0}

        def handler(method: str, url: str) -> FakeResponse:
            state["head_calls"] += 1
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=3600.0)

        first = resolver.resolve("https://www.amazon.com.br/dp/B0TEST")
        second = resolver.resolve("https://www.amazon.com.br/dp/B0TEST")

        assert first is second
        assert state["head_calls"] == 1
        assert resolver.get_metrics().cached == 1
        assert resolver.get_metrics().resolved == 1

    def test_cache_expires_after_ttl(self) -> None:
        import time

        state = {"head_calls": 0}

        def handler(method: str, url: str) -> FakeResponse:
            state["head_calls"] += 1
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=0.05)

        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")
        assert state["head_calls"] == 1

        time.sleep(0.07)
        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")
        assert state["head_calls"] == 2

    def test_cache_disabled_when_ttl_zero(self) -> None:
        state = {"head_calls": 0}

        def handler(method: str, url: str) -> FakeResponse:
            state["head_calls"] += 1
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=0.0)

        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")
        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")

        assert state["head_calls"] == 2
        assert resolver.get_metrics().cached == 0

    def test_failures_are_not_cached(self) -> None:
        state = {"head_calls": 0}

        def handler(method: str, url: str) -> FakeResponse:
            state["head_calls"] += 1
            raise requests.exceptions.Timeout("timed out")

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=3600.0, max_retries=0)

        resolver.resolve("https://bit.ly/abc")
        resolver.resolve("https://bit.ly/abc")

        assert state["head_calls"] == 2


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


class TestResolverMetrics:
    def test_outcome_counters(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)), cache_ttl=0.0)

        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")  # resolved
        resolver.resolve("")  # invalid
        resolver.resolve("not a url")  # invalid

        metrics = resolver.get_metrics()
        assert metrics.resolved == 1
        assert metrics.failed == 2
        assert metrics.invalid_urls == 2
        assert metrics.average_resolution_time >= 0

    def test_timeout_counter(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            raise requests.exceptions.Timeout("timed out")

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=0.0, max_retries=0)
        result = resolver.resolve("https://bit.ly/abc")

        assert not result.ok
        assert result.reason == "timeout"
        assert resolver.get_metrics().timeouts == 1
        assert resolver.get_metrics().failed == 1

    def test_redirect_loop_counter(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            return FakeResponse(302, {"Location": "https://www.amazon.com.br/loop"}, url=url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=0.0, max_retries=0)
        result = resolver.resolve("https://www.amazon.com.br/start")

        assert result.reason == "redirect_loop"
        assert resolver.get_metrics().redirect_loops == 1

    def test_aggregator_counter(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            if url == "https://x.com/a":
                return FakeResponse(302, {"Location": "https://promobit.com.br/ofertas/1"}, url=url)
            return _ok(url)

        resolver = CanonicalUrlResolver(session=FakeSession(handler), cache_ttl=0.0)
        result = resolver.resolve("https://x.com/a")

        assert result.reason == "aggregator"
        assert resolver.get_metrics().aggregator_urls == 1

    def test_metrics_dict_exposes_required_keys(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)), cache_ttl=0.0)
        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")

        data = resolver.get_metrics_dict()
        for key in (
            "resolved",
            "failed",
            "cached",
            "timeouts",
            "redirect_loops",
            "invalid_urls",
            "aggregator_urls",
            "average_resolution_time",
        ):
            assert key in data

    def test_reset_metrics(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)), cache_ttl=0.0)
        resolver.resolve("https://www.amazon.com.br/dp/B0TEST")
        assert resolver.get_metrics().resolved == 1

        resolver.reset_metrics()
        assert resolver.get_metrics().resolved == 0


# ---------------------------------------------------------------------------
# Retry policy
# ---------------------------------------------------------------------------


class TestResolverRetry:
    def test_retries_transient_failures_then_succeeds(self) -> None:
        state = {"calls": 0}

        def handler(method: str, url: str) -> FakeResponse:
            state["calls"] += 1
            if state["calls"] <= 2:
                raise requests.exceptions.ConnectionError("down")
            return _ok(url)

        session = FakeSession(handler)
        resolver = CanonicalUrlResolver(session=session, max_retries=2, retry_backoff=0.0)

        result = resolver.resolve("https://www.amazon.com.br/dp/B0TEST")

        assert result.ok
        assert session.head_calls == 3

    def test_exhausts_retries_marks_pending(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            raise requests.exceptions.Timeout("timed out")

        session = FakeSession(handler)
        resolver = CanonicalUrlResolver(session=session, max_retries=2, retry_backoff=0.0)

        result = resolver.resolve("https://bit.ly/abc")

        assert not result.ok
        assert result.reason == "timeout"
        assert session.head_calls == 3

    def test_store_url_kept_canonical_after_retries(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            raise requests.exceptions.Timeout("timed out")

        session = FakeSession(handler)
        resolver = CanonicalUrlResolver(session=session, max_retries=2, retry_backoff=0.0)

        result = resolver.resolve("https://www.amazon.com.br/dp/B0TEST")

        assert result.ok
        assert result.reason == "kept_canonical"
        assert session.head_calls == 3

    def test_no_retry_when_max_retries_zero(self) -> None:
        def handler(method: str, url: str) -> FakeResponse:
            raise requests.exceptions.ConnectionError("down")

        session = FakeSession(handler)
        resolver = CanonicalUrlResolver(session=session, max_retries=0, retry_backoff=0.0)

        result = resolver.resolve("https://bit.ly/abc")

        assert not result.ok
        assert result.reason == "connection_error"
        assert session.head_calls == 1


# ---------------------------------------------------------------------------
# Strategy pattern
# ---------------------------------------------------------------------------


class TestResolverStrategies:
    def test_amazon_strategy_canonicalizes_asin(self) -> None:
        from app.services.url_resolution_strategies import AmazonResolutionStrategy

        strategy = AmazonResolutionStrategy()
        assert (
            strategy.canonicalize("https://www.amazon.com.br/gp/product/B0TESTPROD?utm_source=x")
            == "https://www.amazon.com.br/dp/B0TESTPROD"
        )

    def test_strategy_selection_by_domain(self) -> None:
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)), cache_ttl=0.0)

        assert resolver._select_strategy("https://www.amazon.com.br/x").name == "amazon"
        assert resolver._select_strategy("https://www.shopee.com.br/x").name == "shopee"
        assert resolver._select_strategy("https://www.mercadolivre.com.br/x").name == "mercadolivre"
        assert resolver._select_strategy("https://kabum.com.br/x").name == "generic"

    def test_custom_strategy_injected(self) -> None:
        from app.services.url_resolution_strategies import BaseResolutionStrategy

        class CustomStrategy(BaseResolutionStrategy):
            name = "custom"

            def matches(self, url: str) -> bool:
                return "custom.com" in url

            def canonicalize(self, url: str) -> str:
                return "https://custom.example/clean"

        resolver = CanonicalUrlResolver(
            session=FakeSession(lambda m, u: _ok(u)),
            cache_ttl=0.0,
            strategies=[CustomStrategy()],
        )

        result = resolver.resolve("https://www.custom.com/product?utm_source=x")

        assert result.ok
        assert result.resolved_url == "https://custom.example/clean"

    def test_provider_specific_resolution_unchanged(self) -> None:
        # Existing consumers must keep receiving the same canonical output.
        resolver = CanonicalUrlResolver(session=FakeSession(lambda m, u: _ok(u)), cache_ttl=0.0)

        assert (
            resolver.resolve("https://www.amazon.com.br/dp/B0TEST?utm_source=x").resolved_url
            == "https://www.amazon.com.br/dp/B0TEST"
        )
        assert (
            resolver.resolve("https://www.shopee.com.br/product/123?gclid=x").resolved_url
            == "https://www.shopee.com.br/product/123"
        )
        assert (
            resolver.resolve("https://www.mercadolivre.com.br/MLA-123?utm_campaign=x").resolved_url
            == "https://www.mercadolivre.com.br/MLA-123"
        )
