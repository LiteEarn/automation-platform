"""ProviderFactory — maps provider names to their instances.

Follows the Factory Pattern: providers register themselves by name,
and the factory creates/configured instances on demand.
"""

from __future__ import annotations

from typing import Type

from loguru import logger

from app.affiliate.providers.base import AffiliateProvider


class ProviderFactory:
    """Registry and factory for affiliate providers.

    Usage:
        factory = ProviderFactory()
        factory.register("amazon", AmazonProvider)
        provider = factory.create("amazon", api_key="...", configuration={...})
    """

    def __init__(self) -> None:
        self._registry: dict[str, Type[AffiliateProvider]] = {}
        self._instances: dict[str, AffiliateProvider] = {}

    def register(self, name: str, provider_cls: Type[AffiliateProvider]) -> None:
        """Register a provider class by name."""
        self._registry[name] = provider_cls
        logger.debug("Provider registered: {}", name)

    def create(self, name: str, **kwargs) -> AffiliateProvider:
        """Create and cache a provider instance."""
        if name in self._instances:
            return self._instances[name]

        provider_cls = self._registry.get(name)
        if provider_cls is None:
            raise ValueError(f"Unknown provider: {name}. Available: {list(self._registry.keys())}")

        instance = provider_cls(**kwargs)
        self._instances[name] = instance
        return instance

    def get_available(self) -> list[str]:
        """Return names of all registered providers."""
        return list(self._registry.keys())

    def get_instance(self, name: str) -> AffiliateProvider | None:
        """Return a cached provider instance, or None."""
        return self._instances.get(name)


def build_default_factory() -> ProviderFactory:
    """Create a ProviderFactory with all built-in providers registered."""
    from app.affiliate.providers.amazon import AmazonProvider
    from app.affiliate.providers.aliexpress import AliExpressProvider
    from app.affiliate.providers.mercadolivre import MercadoLivreProvider
    from app.affiliate.providers.shopee import ShopeeProvider

    factory = ProviderFactory()
    factory.register("amazon", AmazonProvider)
    factory.register("shopee", ShopeeProvider)
    factory.register("mercadolivre", MercadoLivreProvider)
    factory.register("aliexpress", AliExpressProvider)
    return factory
