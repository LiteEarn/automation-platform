"""Promotion validator.

Checks the promotion record itself: the promotion URL must be a valid
http(s) URL and the promotion status should be active. Requires a
promotion to evaluate.
"""

from __future__ import annotations

from datetime import datetime, timezone

from urllib.parse import urlparse

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator


class PromotionValidator(QualityValidator):
    """Evaluates promotion record quality."""

    name = "promotion"

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        if promotion is None:
            return self._result(
                0,
                "Promotion validation not applicable: no promotion data",
                applicable=False,
            )

        url = (promotion.promotion_url or "").strip()
        parsed = urlparse(url)
        if not url or parsed.scheme not in ("http", "https") or not parsed.netloc:
            return self._result(
                0,
                "Promotion URL is missing or not a valid http(s) URL",
                metadata={"promotion_url": promotion.promotion_url},
            )

        status = promotion.status.value if hasattr(promotion.status, "value") else promotion.status
        if status == "expired":
            return self._result(0, "Promotion is expired", metadata={"status": status})
        if status != "active":
            return self._result(
                60,
                f"Promotion status is '{status}'",
                warnings=[f"Promotion is not active ({status})"],
            )

        now = datetime.now(timezone.utc)
        if promotion.posted_at is not None and promotion.posted_at > now:
            return self._result(
                80,
                "Promotion post date is in the future",
                warnings=["posted_at is in the future"],
            )

        return self._result(100, "Promotion record is valid")
