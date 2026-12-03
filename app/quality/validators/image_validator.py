"""Image validator.

Checks that the product image URL is present, absolute, served over HTTPS
and (when reachability checks are enabled) reachable. Network failures are
treated as warnings, never as hard failures, so validation stays robust.
"""

from __future__ import annotations

from typing import Any

import requests
from loguru import logger

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.quality.domain.validation import ValidationResult
from app.quality.validators.base import QualityValidator


class ImageValidator(QualityValidator):
    """Evaluates product image URL quality."""

    name = "image"

    def __init__(
        self,
        timeout: float = 2.0,
        check_reachable: bool = True,
        session: Any | None = None,
    ) -> None:
        self._timeout = timeout
        self._check_reachable = check_reachable
        self._session = session

    def validate(
        self,
        product: Product,
        promotion: Promotion | None = None,
    ) -> ValidationResult:
        url = (product.image_url or "").strip()

        if not url:
            return self._result(0, "Product image URL is missing")

        if not (url.startswith("https://") or url.startswith("http://")):
            return self._result(0, "Product image URL is not a valid http(s) URL")

        if not url.startswith("https://"):
            return self._result(
                60,
                "Product image URL is not served over HTTPS",
                warnings=["Image URL uses HTTP"],
            )

        if self._check_reachable:
            reachable = self._check_url_reachable(url)
            if reachable is False:
                return self._result(
                    80,
                    "Product image URL is not reachable",
                    warnings=["Image could not be fetched"],
                )
            if reachable is None:
                return self._result(
                    90,
                    "Product image URL is valid; reachability could not be verified",
                    warnings=["Image reachability check failed"],
                )

        return self._result(100, "Product image URL is valid and reachable")

    def _check_url_reachable(self, url: str) -> bool | None:
        """Return True/False for reachability, or None when unknown."""
        try:
            client = self._session or requests
            response = client.head(url, timeout=self._timeout, allow_redirects=True)
            return response.status_code < 400
        except requests.exceptions.RequestException as exc:
            logger.debug("Image reachability check failed for {}: {}", url, exc)
            return None
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Image reachability check error for {}: {}", url, exc)
            return None
