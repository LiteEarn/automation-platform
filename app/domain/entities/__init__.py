"""Domain entities for the Deals Collector module.

These are pure data containers with no persistence or infrastructure
dependencies.  They belong to the innermost layer of the Clean
Architecture and must never import from outer layers.
"""

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion

__all__ = ["Product", "Promotion"]
