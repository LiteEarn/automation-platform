"""Deterministic hashing utilities for entity deduplication."""

from __future__ import annotations

import hashlib


def _normalise(value: str) -> str:
    """Lowercase, strip whitespace, collapse multiple spaces."""
    return " ".join(value.lower().strip().split())


def product_hash(store: str, product_url: str) -> str:
    """Generate a deterministic SHA-256 hash for a product.

    Parameters
    ----------
    store:
        Canonical store name (e.g. ``"magazine-luiza"``).
    product_url:
        Cleaned product URL.

    Returns
    -------
    str
        Hex digest of the SHA-256 hash.
    """
    key = f"{_normalise(store)}|{_normalise(product_url)}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def promotion_hash(product_id: int, current_price: float, promotion_url: str, posted_at: str) -> str:
    """Generate a deterministic SHA-256 hash for a promotion.

    Parameters
    ----------
    product_id:
        Database ID of the parent product.
    current_price:
        Normalised current price.
    promotion_url:
        Cleaned promotion URL.
    posted_at:
        ISO-8601 timestamp of when the promotion was posted.

    Returns
    -------
    str
        Hex digest of the SHA-256 hash.
    """
    key = f"{product_id}|{current_price:.2f}|{_normalise(promotion_url)}|{_normalise(posted_at)}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()
