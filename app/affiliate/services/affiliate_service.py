"""AffiliateService — orchestrates affiliate link generation.

This is the main entry point for the affiliate engine. It:
1. Receives products and the desired providers
2. Uses URL detection to auto-select providers when not specified
3. Uses the ProviderFactory to get provider instances
4. Delegates link generation to the correct provider
5. Persists the generated links via the repository
6. Tracks statistics via AffiliateStatsService
"""

from __future__ import annotations

import time

from loguru import logger

from app.affiliate.models.affiliate_link import AffiliateLink
from app.affiliate.repositories.base import AffiliateLinkRepository, AffiliateProgramRepository
from app.affiliate.providers.url_detector import URLDetector
from app.affiliate.providers.link_resolver import LinkResolver
from app.affiliate.services.provider_factory import ProviderFactory
from app.affiliate.services.stats_service import AffiliateStatsService, GenerationStats
from app.affiliate.services.error_handling import CircuitBreaker, RateLimiter, RetryExhaustedError
from app.domain.entities.product import Product
from app.services.canonical_url_resolver import AGGREGATOR_DOMAINS


class AffiliateService:
    """Service layer for affiliate link operations.

    Supports:
    - Single product link generation
    - Batch generation (all products, missing only, by provider)
    - URL-based provider detection
    - Short URL resolution
    - Link cache (duplicate prevention)
    - Statistics tracking
    - Circuit breaker and rate limiting per provider
    """

    def __init__(
        self,
        program_repo: AffiliateProgramRepository,
        link_repo: AffiliateLinkRepository,
        provider_factory: ProviderFactory,
        stats_service: AffiliateStatsService | None = None,
        url_detector: URLDetector | None = None,
        link_resolver: LinkResolver | None = None,
    ) -> None:
        self._program_repo = program_repo
        self._link_repo = link_repo
        self._factory = provider_factory
        self._stats = stats_service or AffiliateStatsService()
        self._detector = url_detector or URLDetector()
        self._resolver = link_resolver or LinkResolver()
        self._circuit_breakers: dict[str, CircuitBreaker] = {}
        self._rate_limiters: dict[str, RateLimiter] = {}

    def generate_links(
        self,
        product: Product,
        providers: list[str] | None = None,
        campaign: str = "",
        sub_id: str = "",
    ) -> list[AffiliateLink]:
        """Generate affiliate links for a product across the specified providers.

        Args:
            product: The product to generate links for.
            providers: Provider names to use. If None, auto-detects from URL
                      or falls back to all enabled programs.
            campaign: Optional campaign identifier.
            sub_id: Optional sub-tracking identifier.

        Returns:
            List of generated AffiliateLink entities.
        """
        if not product.store_url:
            logger.warning(
                "Product {} has no canonical store URL (resolution pending); "
                "skipping affiliate generation",
                product.id,
            )
            return []

        if self._is_aggregator_url(product.store_url):
            logger.warning(
                "Product {} store URL is a deal aggregator ({}); "
                "skipping affiliate generation",
                product.id, product.store_url,
            )
            return []

        if providers is None:
            providers = self._detect_providers(product.store_url)
            if not providers:
                programs = self._program_repo.find_enabled()
                providers = [p.provider for p in programs]

        results: list[AffiliateLink] = []

        for provider_name in providers:
            try:
                link = self._generate_one(product, provider_name, campaign, sub_id)
                if link:
                    results.append(link)
            except Exception as exc:
                logger.error(
                    "Failed to generate {} link for product {}: {}",
                    provider_name, product.id, exc,
                )

        logger.info(
            "Generated {} affiliate links for product {}",
            len(results), product.id,
        )
        return results

    def generate_for_product(
        self,
        product_id: int,
        product: Product,
        providers: list[str] | None = None,
        campaign: str = "",
        sub_id: str = "",
    ) -> list[AffiliateLink]:
        """Generate affiliate links for a single product by ID.

        This is the primary entry point for CLI commands.
        Returns the generated (or cached) links.
        """
        return self.generate_links(product, providers, campaign, sub_id)

    def generate_for_all(
        self,
        products: list[Product],
        providers: list[str] | None = None,
        campaign: str = "",
        sub_id: str = "",
    ) -> GenerationStats:
        """Generate affiliate links for all products.

        Processes every product, respecting the link cache
        (existing links are skipped).
        """
        stats = self._stats.start_run()
        start_time = time.monotonic()

        for product in products:
            stats.products_processed += 1
            try:
                links = self.generate_links(product, providers, campaign, sub_id)
                if not links:
                    stats.products_skipped += 1
            except Exception as exc:
                logger.error("Error processing product {}: {}", product.id, exc)
                stats.errors += 1

        stats.execution_time = time.monotonic() - start_time
        self._stats.finish_run()
        return stats

    def generate_missing(
        self,
        products: list[Product],
        providers: list[str] | None = None,
        campaign: str = "",
        sub_id: str = "",
    ) -> GenerationStats:
        """Generate affiliate links only for products missing links.

        Checks which products already have links for each provider
        and only generates new ones where needed.
        """
        stats = self._stats.start_run()
        start_time = time.monotonic()

        if providers is None:
            programs = self._program_repo.find_enabled()
            providers = [p.provider for p in programs]

        product_ids_with_links: dict[str, set[int]] = {}
        for prov in providers:
            product_ids_with_links[prov] = self._link_repo.find_product_ids_with_link(prov)

        for product in products:
            stats.products_processed += 1
            missing_providers = [
                p for p in providers
                if product.id not in product_ids_with_links.get(p, set())
            ]

            if not missing_providers:
                stats.products_skipped += 1
                continue

            try:
                links = self.generate_links(product, missing_providers, campaign, sub_id)
                if not links:
                    stats.products_skipped += 1
            except Exception as exc:
                logger.error("Error processing product {}: {}", product.id, exc)
                stats.errors += 1

        stats.execution_time = time.monotonic() - start_time
        self._stats.finish_run()
        return stats

    def generate_by_provider(
        self,
        products: list[Product],
        provider: str,
        campaign: str = "",
        sub_id: str = "",
    ) -> GenerationStats:
        """Generate affiliate links for a specific provider across all products."""
        return self.generate_missing(products, [provider], campaign, sub_id)

    def get_links_for_product(self, product_id: int) -> list[AffiliateLink]:
        """Get all existing affiliate links for a product."""
        return self._link_repo.find_by_product(product_id)

    def get_stats(self) -> dict:
        """Return affiliate link statistics."""
        total = self._link_repo.count()
        by_provider = self._link_repo.count_by_provider()
        programs = self._program_repo.find_all()
        enabled = [p for p in programs if p.enabled]

        return {
            "total_links": total,
            "links_by_provider": by_provider,
            "total_programs": len(programs),
            "enabled_programs": len(enabled),
            "providers": [p.provider for p in enabled],
        }

    def get_stats_service(self) -> AffiliateStatsService:
        """Return the statistics service instance."""
        return self._stats

    def _detect_providers(self, url: str) -> list[str]:
        """Detect provider from URL."""
        provider = self._detector.detect(url)
        return [provider] if provider else []

    @staticmethod
    def _is_aggregator_url(url: str) -> bool:
        """Return True if the URL points to a deal aggregator domain."""
        from urllib.parse import urlparse

        if not url:
            return False
        host = (urlparse(url).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host in AGGREGATOR_DOMAINS

    def _get_circuit_breaker(self, provider_name: str) -> CircuitBreaker:
        """Get or create circuit breaker for a provider."""
        if provider_name not in self._circuit_breakers:
            self._circuit_breakers[provider_name] = CircuitBreaker(
                failure_threshold=5, recovery_timeout=60.0, name=provider_name,
            )
        return self._circuit_breakers[provider_name]

    def _get_rate_limiter(self, provider_name: str) -> RateLimiter:
        """Get or create rate limiter for a provider."""
        if provider_name not in self._rate_limiters:
            self._rate_limiters[provider_name] = RateLimiter(
                max_calls=10, period=1.0, name=provider_name,
            )
        return self._rate_limiters[provider_name]

    def _generate_one(
        self,
        product: Product,
        provider_name: str,
        campaign: str,
        sub_id: str,
    ) -> AffiliateLink | None:
        """Generate and persist a single affiliate link.

        Handles:
        - Cache check (returns existing link if found)
        - Circuit breaker (skips provider if open)
        - Rate limiting
        - Short URL resolution
        - Link generation and persistence
        """
        start_time = time.monotonic()

        # Cache check
        existing = self._link_repo.find_one(product.id, provider_name, campaign)
        if existing:
            logger.debug(
                "Cache hit: link exists for product {} provider {} campaign '{}'",
                product.id, provider_name, campaign,
            )
            self._stats.record_cache_hit(provider_name)
            return existing

        # Circuit breaker check
        cb = self._get_circuit_breaker(provider_name)
        if not cb.allow_request():
            logger.warning(
                "Circuit breaker open for provider '{}', skipping product {}",
                provider_name, product.id,
            )
            return None

        # Rate limiting
        limiter = self._get_rate_limiter(provider_name)
        if not limiter.wait(timeout=10.0):
            logger.warning("Rate limit timeout for provider '{}'", provider_name)
            return None

        # Resolve short URLs
        original_url = product.store_url
        resolved_url = self._resolver.resolve(original_url)

        # Ensure provider is instantiated with program credentials
        program = self._program_repo.find_by_provider(provider_name)
        kwargs = {}
        if program:
            kwargs = {
                "api_key": program.api_key,
                "api_secret": program.api_secret,
                "configuration": program.configuration,
            }

        try:
            provider = self._factory.create(provider_name, **kwargs)
        except ValueError:
            logger.warning("Provider '{}' not registered in factory", provider_name)
            cb.record_failure()
            self._stats.record_error(provider_name, time.monotonic() - start_time)
            return None

        try:
            # Create a temporary product with resolved URL for link generation.
            # Both product_url and store_url stay canonical (never original_url).
            if resolved_url != original_url:
                product_data = product.model_dump()
                product_data["product_url"] = resolved_url
                product_data["store_url"] = resolved_url
                product = Product(**product_data)

            link = provider.generate_link(product, campaign=campaign, sub_id=sub_id)
            link.short_url = resolved_url if resolved_url != original_url else ""
            saved = self._link_repo.save(link)
            cb.record_success()
            elapsed = time.monotonic() - start_time
            self._stats.record_link_created(provider_name, elapsed)
            logger.debug(
                "Created affiliate link id={} for product {} via {} ({:.2f}s)",
                saved.id, product.id, provider_name, elapsed,
            )
            return saved
        except Exception as exc:
            cb.record_failure()
            elapsed = time.monotonic() - start_time
            self._stats.record_error(provider_name, elapsed)
            logger.error(
                "Provider '{}' failed for product {}: {}",
                provider_name, product.id, exc,
            )
            return None
