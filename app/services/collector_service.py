"""Collector orchestration service.

Coordinates the full pipeline:
1. Run every enabled collector
2. Normalise raw data into domain entities
3. Deduplicate against existing data
4. Persist new records
5. Return execution statistics
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from loguru import logger

from app.collectors.base import BaseCollector
from app.collectors.gatry import GatryCollector
from app.collectors.pelando import PelandoCollector
from app.collectors.promobit import PromobitCollector
from app.core.config import AppConfig
from app.core.hashing import product_hash
from app.domain.repositories.base import ProductRepository, PromotionRepository
from app.services.canonical_url_resolver import CanonicalUrlResolver
from app.services.deduplication_service import DeduplicationService
from app.services.normalization_service import NormalizationService


@dataclass
class CollectorStats:
    """Statistics for a single collector run."""

    source: str
    collected: int = 0
    products_created: int = 0
    promotions_saved: int = 0
    duplicates: int = 0
    errors: int = 0
    pending_resolutions: int = 0


@dataclass
class ExecutionStats:
    """Aggregate statistics for a full collection run."""

    collector_stats: list[CollectorStats] = field(default_factory=list)
    total_products_created: int = 0
    total_existing_products: int = 0
    total_new_promotions: int = 0
    total_duplicates: int = 0
    execution_time: float = 0.0

    @property
    def total_collected(self) -> int:
        """Total items collected across all sources."""
        return sum(cs.collected for cs in self.collector_stats)


class CollectorService:
    """Orchestrates the full collection -> resolution -> normalisation ->
    deduplication -> persistence pipeline."""

    def __init__(
        self,
        config: AppConfig,
        product_repo: ProductRepository,
        promotion_repo: PromotionRepository,
        resolver: CanonicalUrlResolver | None = None,
    ) -> None:
        self._config = config
        self._resolver = resolver or CanonicalUrlResolver()
        self._norm = NormalizationService()
        self._dedup = DeduplicationService(product_repo, promotion_repo)
        self._product_repo = product_repo
        self._promotion_repo = promotion_repo
        self._collectors = self._build_collectors()

    def _build_collectors(self) -> list[BaseCollector]:
        """Return the list of collector instances enabled in config."""
        collectors: list[BaseCollector] = []
        cfg = self._config.collectors

        if cfg.promobit:
            collectors.append(PromobitCollector())
        if cfg.pelando:
            collectors.append(PelandoCollector())
        if cfg.gatry:
            collectors.append(GatryCollector())

        return collectors

    def run(self) -> ExecutionStats:
        """Execute the full collection pipeline."""
        stats = ExecutionStats()
        start = time.time()

        logger.info("Starting collection with {} collectors", len(self._collectors))

        for collector in self._collectors:
            cs = self._run_collector(collector)
            stats.collector_stats.append(cs)

        dedup_result = self._dedup.get_result()
        stats.total_products_created = sum(cs.products_created for cs in stats.collector_stats)
        stats.total_existing_products = dedup_result.existing_products
        stats.total_new_promotions = sum(cs.promotions_saved for cs in stats.collector_stats)
        stats.total_duplicates = sum(cs.duplicates for cs in stats.collector_stats)
        stats.execution_time = time.time() - start

        logger.info(
            "Collection finished in {:.1f}s - Products: {} new, {} existing | "
            "Promotions: {} new, {} duplicates",
            stats.execution_time,
            stats.total_products_created,
            stats.total_existing_products,
            stats.total_new_promotions,
            stats.total_duplicates,
        )

        return stats

    def _run_collector(self, collector: BaseCollector) -> CollectorStats:
        """Run a single collector through the full pipeline."""
        cs = CollectorStats(source=collector.source_name)

        try:
            raw_items = collector.collect()
            cs.collected = len(raw_items)
        except Exception as exc:
            cs.errors += 1
            logger.error("Collector '{}' failed: {}", collector.source_name, exc)
            return cs

        pairs = self._norm.normalize_batch(raw_items)

        for product, promotion in pairs:
            self._persist_pair(product, promotion, cs)

        return cs

    def _persist_pair(
        self,
        product,
        promotion,
        stats: CollectorStats,
    ) -> None:
        """Resolve the canonical URL, deduplicate and persist a pair."""
        original_url = product.product_url
        product.original_url = original_url

        result = self._resolver.resolve(original_url)
        if result.ok:
            product.product_url = result.resolved_url
            product.store_url = result.resolved_url
            product.resolution_status = "resolved"
            product.hash = product_hash(product.store, product.product_url)
        else:
            # Resolution failed: keep the aggregator URL only for
            # traceability and mark the product as pending so the affiliate
            # engine never generates an invalid link from it.
            product.product_url = ""
            product.store_url = ""
            product.resolution_status = "pending"
            product.hash = product_hash(product.store, original_url)
            stats.pending_resolutions += 1
            logger.error(
                "Product '{}' marked pending (url={}): {}",
                product.title[:50], original_url, result.error,
            )

        existing_product = self._dedup.find_existing_product(product)
        if existing_product is not None:
            product = existing_product
        else:
            product = self._product_repo.save(product)
            stats.products_created += 1

        promotion.product_id = product.id  # type: ignore[assignment]
        promotion.hash = self._norm.compute_promotion_hash(product.id, promotion)  # type: ignore[assignment]

        if self._dedup.is_promotion_duplicate(promotion):
            stats.duplicates += 1
            return

        self._promotion_repo.save(promotion)
        stats.promotions_saved += 1
