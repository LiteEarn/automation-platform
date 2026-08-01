"""Abstract repository interfaces.

Following the Dependency Inversion Principle, higher layers (services)
depend on these abstractions while lower layers (persistence) provide
concrete implementations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion


class ProductRepository(ABC):
    """Interface for product persistence operations."""

    @abstractmethod
    def find_by_hash(self, hash_value: str) -> Optional[Product]:
        """Return the product matching *hash_value*, or ``None``."""

    @abstractmethod
    def find_by_url(self, url: str) -> Optional[Product]:
        """Return the product whose ``product_url`` matches *url*, or ``None``."""

    @abstractmethod
    def save(self, product: Product) -> Product:
        """Persist a new product and return it with a generated ``id``."""

    @abstractmethod
    def update(self, product: Product) -> Product:
        """Update an existing product and return the refreshed entity."""

    @abstractmethod
    def find_all(self) -> List[Product]:
        """Return every stored product."""

    @abstractmethod
    def count(self) -> int:
        """Return the total number of stored products."""


class PromotionRepository(ABC):
    """Interface for promotion persistence operations."""

    @abstractmethod
    def exists(self, hash_value: str) -> bool:
        """Return ``True`` if a promotion with *hash_value* already exists."""

    @abstractmethod
    def save(self, promotion: Promotion) -> Promotion:
        """Persist a new promotion and return it with a generated ``id``."""

    @abstractmethod
    def find_latest(self, limit: int = 20) -> List[Promotion]:
        """Return the most recent *limit* promotions."""

    @abstractmethod
    def find_all(self) -> List[Promotion]:
        """Return every stored promotion."""

    @abstractmethod
    def count(self) -> int:
        """Return the total number of stored promotions."""

    @abstractmethod
    def count_by_source(self) -> Dict[str, int]:
        """Return a mapping of source name to promotion count."""
