"""Quality validators.

Each validator is an independent check in the :mod:`Strategy` sense and can
be built through :func:`build_default_validators`.
"""

from __future__ import annotations

from app.domain.repositories.base import ProductRepository, PromotionRepository
from app.quality.validators.affiliate_eligibility_validator import AffiliateEligibilityValidator
from app.quality.validators.base import QualityValidator
from app.quality.validators.canonical_url_validator import CanonicalUrlValidator
from app.quality.validators.category_validator import CategoryValidator
from app.quality.validators.duplicate_validator import DuplicateValidator
from app.quality.validators.image_validator import ImageValidator
from app.quality.validators.price_validator import PriceValidator
from app.quality.validators.product_title_validator import ProductTitleValidator
from app.quality.validators.promotion_validator import PromotionValidator
from app.quality.validators.store_validator import StoreValidator


def build_default_validators(
    product_repo: ProductRepository | None = None,
    promotion_repo: PromotionRepository | None = None,
) -> list[QualityValidator]:
    """Return the default set of validators wired with repositories.

    Args:
        product_repo: Repository used by the duplicate check.
        promotion_repo: Repository used by the duplicate check.

    Returns:
        A list of validator instances in a deterministic order.
    """
    return [
        CanonicalUrlValidator(),
        ProductTitleValidator(),
        PriceValidator(),
        ImageValidator(),
        StoreValidator(),
        CategoryValidator(),
        PromotionValidator(),
        DuplicateValidator(product_repo=product_repo, promotion_repo=promotion_repo),
        AffiliateEligibilityValidator(),
    ]


__all__ = [
    "AffiliateEligibilityValidator",
    "CanonicalUrlValidator",
    "CategoryValidator",
    "DuplicateValidator",
    "ImageValidator",
    "PriceValidator",
    "ProductTitleValidator",
    "PromotionValidator",
    "QualityValidator",
    "StoreValidator",
    "build_default_validators",
]
