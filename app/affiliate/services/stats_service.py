"""Affiliate statistics service.

Tracks and reports metrics for affiliate link generation operations.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from loguru import logger


@dataclass
class ProviderStats:
    """Statistics for a single provider."""

    provider: str
    links_generated: int = 0
    cache_hits: int = 0
    errors: int = 0
    total_time: float = 0.0

    @property
    def avg_time(self) -> float:
        """Average time per link generation."""
        total = self.links_generated + self.cache_hits
        return self.total_time / total if total > 0 else 0.0


@dataclass
class GenerationStats:
    """Statistics for a single generation run."""

    products_processed: int = 0
    products_skipped: int = 0
    links_created: int = 0
    cache_hits: int = 0
    errors: int = 0
    execution_time: float = 0.0
    provider_stats: dict[str, ProviderStats] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert stats to a dictionary."""
        return {
            "products_processed": self.products_processed,
            "products_skipped": self.products_skipped,
            "links_created": self.links_created,
            "cache_hits": self.cache_hits,
            "errors": self.errors,
            "execution_time": round(self.execution_time, 3),
            "provider_stats": {
                name: {
                    "links_generated": ps.links_generated,
                    "cache_hits": ps.cache_hits,
                    "errors": ps.errors,
                    "avg_time": round(ps.avg_time, 4),
                }
                for name, ps in self.provider_stats.items()
            },
        }


class AffiliateStatsService:
    """Tracks statistics across affiliate operations.

    Maintains running totals and per-provider breakdowns for
    link generation, cache hits, and errors.
    """

    def __init__(self) -> None:
        self._current: GenerationStats | None = None
        self._history: list[GenerationStats] = []
        self._provider_stats: dict[str, ProviderStats] = {}

    def start_run(self) -> GenerationStats:
        """Start a new generation run and return its stats object."""
        self._current = GenerationStats()
        logger.info("AffiliateStats: run started")
        return self._current

    def record_product_processed(self, provider: str | None = None) -> None:
        """Record that a product was processed."""
        if self._current:
            self._current.products_processed += 1
        if provider:
            self._get_provider_stats(provider)

    def record_product_skipped(self) -> None:
        """Record that a product was skipped (already has link)."""
        if self._current:
            self._current.products_skipped += 1

    def record_link_created(self, provider: str, elapsed: float = 0.0) -> None:
        """Record that a new affiliate link was created."""
        if self._current:
            self._current.links_created += 1
            self._current.execution_time += elapsed
        ps = self._get_provider_stats(provider)
        ps.links_generated += 1
        ps.total_time += elapsed

    def record_cache_hit(self, provider: str) -> None:
        """Record a cache hit (existing link reused)."""
        if self._current:
            self._current.cache_hits += 1
        ps = self._get_provider_stats(provider)
        ps.cache_hits += 1

    def record_error(self, provider: str, elapsed: float = 0.0) -> None:
        """Record an error during link generation."""
        if self._current:
            self._current.errors += 1
            self._current.execution_time += elapsed
        ps = self._get_provider_stats(provider)
        ps.errors += 1
        ps.total_time += elapsed

    def finish_run(self) -> GenerationStats:
        """Finish the current run and archive it."""
        if self._current is None:
            return GenerationStats()

        stats = self._current
        self._history.append(stats)
        self._current = None

        logger.info(
            "AffiliateStats: run finished - {} products, {} links, {} cache hits, {} errors in {:.2f}s",
            stats.products_processed,
            stats.links_created,
            stats.cache_hits,
            stats.errors,
            stats.execution_time,
        )
        return stats

    def get_current_stats(self) -> GenerationStats | None:
        """Get the current in-progress stats."""
        return self._current

    def get_history(self) -> list[GenerationStats]:
        """Get all historical run stats."""
        return list(self._history)

    def get_provider_stats(self) -> dict[str, ProviderStats]:
        """Get accumulated provider statistics."""
        return dict(self._provider_stats)

    def get_summary(self) -> dict[str, Any]:
        """Get a summary of all statistics."""
        total_products = sum(s.products_processed for s in self._history)
        total_links = sum(s.links_created for s in self._history)
        total_cache = sum(s.cache_hits for s in self._history)
        total_errors = sum(s.errors for s in self._history)
        total_time = sum(s.execution_time for s in self._history)

        return {
            "total_runs": len(self._history),
            "total_products_processed": total_products,
            "total_links_created": total_links,
            "total_cache_hits": total_cache,
            "total_errors": total_errors,
            "total_execution_time": round(total_time, 3),
            "providers": {
                name: {
                    "links_generated": ps.links_generated,
                    "cache_hits": ps.cache_hits,
                    "errors": ps.errors,
                    "avg_time": round(ps.avg_time, 4),
                }
                for name, ps in self._provider_stats.items()
            },
        }

    def _get_provider_stats(self, provider: str) -> ProviderStats:
        """Get or create provider stats."""
        if provider not in self._provider_stats:
            self._provider_stats[provider] = ProviderStats(provider=provider)
        return self._provider_stats[provider]
