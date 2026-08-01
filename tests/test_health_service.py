"""Tests for health check service."""

from unittest.mock import MagicMock

from app.affiliate.services.health_service import HealthCheckService, HealthReport, ProviderHealth
from app.affiliate.services.provider_factory import ProviderFactory
from app.affiliate.providers.base import AffiliateProvider


class TestProviderHealth:
    def test_is_healthy(self):
        h = ProviderHealth(
            provider="amazon",
            status="healthy",
            credentials_valid=True,
            api_reachable=True,
            latency_ms=100.0,
        )
        assert h.is_healthy is True

    def test_not_healthy_no_credentials(self):
        h = ProviderHealth(provider="amazon", status="no_credentials")
        assert h.is_healthy is False

    def test_not_healthy_high_latency(self):
        h = ProviderHealth(
            provider="amazon",
            status="healthy",
            credentials_valid=True,
            api_reachable=True,
            latency_ms=10000.0,
        )
        assert h.is_healthy is False

    def test_to_dict(self):
        h = ProviderHealth(provider="amazon", status="healthy")
        d = h.to_dict()
        assert d["provider"] == "amazon"
        assert d["status"] == "healthy"


class TestHealthReport:
    def test_all_healthy(self):
        report = HealthReport(providers=[
            ProviderHealth(provider="a", status="healthy", credentials_valid=True, api_reachable=True, latency_ms=50),
            ProviderHealth(provider="b", status="healthy", credentials_valid=True, api_reachable=True, latency_ms=100),
        ])
        assert report.all_healthy is True
        assert report.healthy_count == 2
        assert report.total_count == 2

    def test_not_all_healthy(self):
        report = HealthReport(providers=[
            ProviderHealth(provider="a", status="healthy", credentials_valid=True, api_reachable=True, latency_ms=50),
            ProviderHealth(provider="b", status="no_credentials"),
        ])
        assert report.all_healthy is False
        assert report.healthy_count == 1

    def test_empty_report(self):
        report = HealthReport()
        assert report.all_healthy is False
        assert report.total_count == 0


class TestHealthCheckService:
    def _make_provider(self, name: str, credentials_ok: bool = True, health_ok: bool = True):
        provider = MagicMock(spec=AffiliateProvider)
        provider.provider_name = name
        provider.validate_credentials.return_value = credentials_ok
        provider.health.return_value = {
            "provider": name,
            "reachable": health_ok,
            "credentials_valid": credentials_ok,
        }
        return provider

    def test_check_provider_healthy(self):
        factory = ProviderFactory()
        provider = self._make_provider("amazon")
        factory.register("amazon", lambda **kw: provider)
        factory.create("amazon")

        service = HealthCheckService(factory)
        health = service.check_provider("amazon")
        assert health.status == "healthy"
        assert health.credentials_valid is True
        assert health.api_reachable is True

    def test_check_provider_no_credentials(self):
        factory = ProviderFactory()
        provider = self._make_provider("amazon", credentials_ok=False)
        factory.register("amazon", lambda **kw: provider)
        factory.create("amazon")

        service = HealthCheckService(factory)
        health = service.check_provider("amazon")
        assert health.status == "no_credentials"
        assert health.credentials_valid is False

    def test_check_provider_unknown(self):
        factory = ProviderFactory()
        service = HealthCheckService(factory)
        health = service.check_provider("nonexistent")
        assert health.status == "error"
        assert "Failed to create provider" in health.error

    def test_check_all(self):
        factory = ProviderFactory()
        p1 = self._make_provider("amazon")
        p2 = self._make_provider("shopee")
        factory.register("amazon", lambda **kw: p1)
        factory.register("shopee", lambda **kw: p2)
        factory.create("amazon")
        factory.create("shopee")

        service = HealthCheckService(factory)
        report = service.check_all()
        assert report.total_count == 2
        assert report.healthy_count == 2
