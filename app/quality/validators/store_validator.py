"""Store validator.

Checks that the product store name is present and reasonably well known.
Unknown stores are a warning (the product may still be valid), a missing
store is a hard issue.
"""

from __future__ import annotations

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator

# Known Brazilian/global retailers this platform typically collects from.
KNOWN_STORES: frozenset[str] = frozenset(
    {
        "amazon",
        "amazon.com.br",
        "mercado livre",
        "mercadolivre",
        "shopee",
        "aliexpress",
        "magazine luiza",
        "magazineluiza",
        "casas bahia",
        "americanas",
        "submarino",
        "shoptime",
        "extra",
        "ponto",
        "ponto fio",
        "netshoes",
        "centauro",
        "renner",
        "c&a",
        "riachuelo",
        "dafiti",
        "carrefour",
        "kabum",
        "terabyte",
        "pichau",
        "fast shop",
        "fastshop",
        "walmart",
        "shein",
        "temu",
        "wish",
        "banggood",
    }
)


class StoreValidator(QualityValidator):
    """Evaluates product store name quality."""

    name = "store"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        store = (product.store or "").strip()

        if not store:
            return self._result(0, "Product store name is missing")

        normalized = store.lower()
        if normalized not in KNOWN_STORES:
            return self._result(
                70,
                f"Store '{store}' is not in the known store list",
                warnings=[f"Unknown store: {store}"],
                metadata={"store": store},
            )

        return self._result(100, f"Store '{store}' is recognized")
