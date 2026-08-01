"""Health check service for affiliate providers.

Verifies provider credentials, API availability, and measures latency.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from app.affiliate.providers.base import AffiliateProvider
from app.affiliate.services.provider_factory import ProviderFactory


@dataclass
class ProviderHealth:
    """Health status for a single provider."""

    provider: str
    status: str = "unknown"
    credentials_valid: bool = False
    api_reachable: bool = False
    latency_ms: float = 0.0
    error: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def is_healthy(self) -> bool:
        """True if the provider is fully operational."""
        return (
            self.status == "healthy"
            and self.credentials_valid
            and self.api_reachable
            and self.latency_ms < 5000
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "provider": self.provider,
            "status": self.status,
            "credentials_valid": self.credentials_valid,
            "api_reachable": self.api_reachable,
            "latency_ms": round(self.latency_ms, 2),
            "error": self.error,
            "details": self.details,
        }


@dataclass
class HealthReport:
    """Aggregated health report for all providers."""

    providers: list[ProviderHealth] = field(default_factory=list)
    checked_at: float = 0.0

    @property
    def all_healthy(self) -> bool:
        """True if all providers are healthy."""
        return all(p.is_healthy for p in self.providers) if self.providers else False

    @property
    def healthy_count(self) -> int:
        """Number of healthy providers."""
        return sum(1 for p in self.providers if p.is_healthy)

    @property
    def total_count(self) -> int:
        """Total number of providers checked."""
        return len(self.providers)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "providers": [p.to_dict() for p in self.providers],
            "healthy_count": self.healthy_count,
            "total_count": self.total_count,
            "all_healthy": self.all_healthy,
            "checked_at": self.checked_at,
        }


class HealthCheckService:
    """Performs health checks on affiliate providers.

    Verifies credentials, measures API latency, and reports
    overall system health.
    """

    def __init__(self, factory: ProviderFactory) -> None:
        self._factory = factory

    def check_provider(self, provider_name: str, **kwargs: Any) -> ProviderHealth:
        """Check health of a single provider."""
        health = ProviderHealth(provider=provider_name)

        try:
            provider = self._factory.create(provider_name, **kwargs)
        except (ValueError, Exception) as exc:
            health.status = "error"
            health.error = f"Failed to create provider: {exc}"
            logger.error("HealthCheck: {} - {}", provider_name, health.error)
            return health

        start = time.monotonic()
        try:
            health.credentials_valid = provider.validate_credentials()
            health.latency_ms = (time.monotonic() - start) * 1000
        except Exception as exc:
            health.status = "error"
            health.error = f"Credential validation failed: {exc}"
            health.latency_ms = (time.monotonic() - start) * 1000
            logger.error("HealthCheck: {} - {}", provider_name, health.error)
            return health

        if not health.credentials_valid:
            health.status = "no_credentials"
            health.api_reachable = False
            return health

        start = time.monotonic()
        try:
            health_info = provider.health()
            health.latency_ms = (time.monotonic() - start) * 1000
            health.api_reachable = health_info.get("reachable", False)
            health.details = {k: v for k, v in health_info.items() if k != "provider"}
            health.status = "healthy" if health.api_reachable else "unreachable"
        except Exception as exc:
            health.status = "error"
            health.error = f"Health check failed: {exc}"
            health.latency_ms = (time.monotonic() - start) * 1000
            logger.error("HealthCheck: {} - {}", provider_name, health.error)

        return health

    def check_all(self, providers: dict[str, Any] | None = None) -> HealthReport:
        """Check health of all registered providers.

        Args:
            providers: Optional dict of provider_name -> kwargs for each provider.
                      If None, checks all registered providers with no args.
        """
        report = HealthReport(checked_at=time.time())

        available = self._factory.get_available()
        for name in available:
            kwargs = {}
            if providers and name in providers:
                kwargs = providers[name]
            health = self.check_provider(name, **kwargs)
            report.providers.append(health)

        logger.info(
            "HealthCheck: {}/{} providers healthy",
            report.healthy_count, report.total_count,
        )
        return report
