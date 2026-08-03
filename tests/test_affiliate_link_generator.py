"""Tests for AffiliateLinkGenerator — the monetized URL resolver."""

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.services.link_generator import AffiliateLinkGenerator
from app.domain.entities.product import Product


class _FakeAffiliateService:
    """Duck-typed AffiliateService stub for deterministic tests."""

    def __init__(self) -> None:
        self.links_by_product: dict[int, list[AffiliateLink]] = {}
        self.generated: list[tuple[int, Product, list[str] | None, str]] = []
        self.fail_generation = False

    def get_links_for_product(self, product_id: int) -> list[AffiliateLink]:
        return list(self.links_by_product.get(product_id, []))

    def generate_for_product(
        self,
        product_id: int,
        product: Product,
        providers: list[str] | None = None,
        campaign: str = "",
    ) -> list[AffiliateLink]:
        if self.fail_generation:
            raise RuntimeError("boom")
        self.generated.append((product_id, product, providers, campaign))
        provider = (providers or ["amazon"])[0]
        return [
            AffiliateLink(
                product_id=product_id,
                provider=provider,
                original_url=product.store_url,
                affiliate_url=f"https://aff.example/{product_id}",
            )
        ]


def _make_product(**overrides) -> Product:
    defaults = {
        "id": 3,
        "title": "Smartphone",
        "store": "Amazon",
        "product_url": "https://amazon.com.br/dp/B0TEST",
        "store_url": "https://amazon.com.br/dp/B0TEST",
    }
    defaults.update(overrides)
    return Product(**defaults)


def _link(affiliate_url: str, status: LinkStatus = LinkStatus.ACTIVE) -> AffiliateLink:
    return AffiliateLink(
        product_id=3,
        provider="amazon",
        original_url="https://amazon.com.br/dp/B0TEST",
        affiliate_url=affiliate_url,
        status=status,
    )


class TestAffiliateLinkGenerator:
    def test_returns_existing_active_link_first(self) -> None:
        service = _FakeAffiliateService()
        service.links_by_product[3] = [
            _link("https://aff.example/inactive", status=LinkStatus.INACTIVE),
            _link("https://aff.example/active"),
        ]
        generator = AffiliateLinkGenerator(service)

        assert generator.resolve_affiliate_url(_make_product()) == "https://aff.example/active"

    def test_falls_back_to_any_existing_link(self) -> None:
        service = _FakeAffiliateService()
        service.links_by_product[3] = [
            _link("https://aff.example/inactive", status=LinkStatus.INACTIVE)
        ]
        generator = AffiliateLinkGenerator(service)

        assert generator.resolve_affiliate_url(_make_product()) == "https://aff.example/inactive"

    def test_generates_when_missing(self) -> None:
        service = _FakeAffiliateService()
        generator = AffiliateLinkGenerator(service, campaign="black_friday")

        url = generator.resolve_affiliate_url(_make_product(), providers=["amazon"])

        assert url == "https://aff.example/3"
        assert len(service.generated) == 1
        generated_id, generated_product, generated_providers, generated_campaign = service.generated[0]
        assert generated_id == 3
        assert generated_providers == ["amazon"]
        assert generated_campaign == "black_friday"
        assert generated_product.store_url == "https://amazon.com.br/dp/B0TEST"

    def test_does_not_generate_when_disabled(self) -> None:
        service = _FakeAffiliateService()
        generator = AffiliateLinkGenerator(service, generate_if_missing=False)

        assert generator.resolve_affiliate_url(_make_product()) == ""
        assert service.generated == []

    def test_generation_failure_returns_empty(self) -> None:
        service = _FakeAffiliateService()
        service.fail_generation = True
        generator = AffiliateLinkGenerator(service)

        assert generator.resolve_affiliate_url(_make_product()) == ""

    def test_unpersisted_product_returns_empty(self) -> None:
        generator = AffiliateLinkGenerator(_FakeAffiliateService())

        assert generator.resolve_affiliate_url(_make_product(id=None)) == ""

    def test_product_without_store_url_returns_empty(self) -> None:
        generator = AffiliateLinkGenerator(_FakeAffiliateService())

        assert generator.resolve_affiliate_url(_make_product(store_url="", product_url="")) == ""
