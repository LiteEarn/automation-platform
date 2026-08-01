"""Tests for affiliate statistics service."""

from app.affiliate.services.stats_service import AffiliateStatsService, GenerationStats, ProviderStats


class TestAffiliateStatsService:
    def setup_method(self):
        self.stats = AffiliateStatsService()

    def test_start_run(self):
        run_stats = self.stats.start_run()
        assert isinstance(run_stats, GenerationStats)
        assert run_stats.products_processed == 0
        assert run_stats.links_created == 0

    def test_record_product_processed(self):
        self.stats.start_run()
        self.stats.record_product_processed("amazon")
        self.stats.record_product_processed("shopee")
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.products_processed == 2

    def test_record_product_skipped(self):
        self.stats.start_run()
        self.stats.record_product_skipped()
        self.stats.record_product_skipped()
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.products_skipped == 2

    def test_record_link_created(self):
        self.stats.start_run()
        self.stats.record_link_created("amazon", elapsed=0.5)
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.links_created == 1
        assert current.execution_time == 0.5

    def test_record_cache_hit(self):
        self.stats.start_run()
        self.stats.record_cache_hit("amazon")
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.cache_hits == 1

    def test_record_error(self):
        self.stats.start_run()
        self.stats.record_error("amazon", elapsed=0.1)
        current = self.stats.get_current_stats()
        assert current is not None
        assert current.errors == 1

    def test_finish_run(self):
        self.stats.start_run()
        self.stats.record_product_processed()
        self.stats.record_link_created("amazon")
        finished = self.stats.finish_run()
        assert finished.products_processed == 1
        assert finished.links_created == 1
        assert self.stats.get_current_stats() is None
        assert len(self.stats.get_history()) == 1

    def test_multiple_runs(self):
        for _ in range(3):
            self.stats.start_run()
            self.stats.record_product_processed()
            self.stats.finish_run()
        assert len(self.stats.get_history()) == 3

    def test_provider_stats_accumulated(self):
        self.stats.start_run()
        self.stats.record_link_created("amazon", elapsed=0.1)
        self.stats.record_link_created("amazon", elapsed=0.2)
        self.stats.record_cache_hit("amazon")
        self.stats.finish_run()

        provider_stats = self.stats.get_provider_stats()
        assert "amazon" in provider_stats
        assert provider_stats["amazon"].links_generated == 2
        assert provider_stats["amazon"].cache_hits == 1

    def test_get_summary(self):
        self.stats.start_run()
        self.stats.record_product_processed()
        self.stats.record_link_created("amazon")
        self.stats.finish_run()

        summary = self.stats.get_summary()
        assert summary["total_runs"] == 1
        assert summary["total_products_processed"] == 1
        assert summary["total_links_created"] == 1

    def test_finish_run_no_current(self):
        result = self.stats.finish_run()
        assert isinstance(result, GenerationStats)


class TestProviderStats:
    def test_avg_time(self):
        ps = ProviderStats(provider="amazon", links_generated=4, total_time=2.0)
        assert ps.avg_time == 0.5

    def test_avg_time_zero(self):
        ps = ProviderStats(provider="amazon")
        assert ps.avg_time == 0.0


class TestGenerationStats:
    def test_to_dict(self):
        stats = GenerationStats(
            products_processed=10,
            links_created=8,
            cache_hits=2,
            errors=1,
            execution_time=1.234,
        )
        d = stats.to_dict()
        assert d["products_processed"] == 10
        assert d["links_created"] == 8
        assert d["execution_time"] == 1.234
