"""Repository interfaces (port layer).

These abstract base classes define the contracts that persistence
implementations must fulfil.  Domain services depend only on these
interfaces -- never on concrete repository classes.
"""

from app.domain.repositories.base import ProductRepository, PromotionRepository

__all__ = ["ProductRepository", "PromotionRepository"]
