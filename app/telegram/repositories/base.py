"""Abstract repository interface for Telegram posts.

Following the Dependency Inversion Principle, higher layers (services)
depend on this abstraction while the persistence layer provides a concrete
implementation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from app.telegram.models.promotion_post import PromotionPost


class PostRepository(ABC):
    """Interface for Telegram post persistence."""

    @abstractmethod
    def save(self, post: PromotionPost) -> PromotionPost:
        """Persist a new post and return it with a generated id."""

    @abstractmethod
    def update(self, post: PromotionPost) -> PromotionPost:
        """Update an existing post and return the refreshed entity."""

    @abstractmethod
    def find_by_id(self, post_id: int) -> Optional[PromotionPost]:
        """Return the post with the given id, or ``None``."""

    @abstractmethod
    def find_by_promotion(self, promotion_id: int) -> list[PromotionPost]:
        """Return every post created for a promotion."""

    @abstractmethod
    def find_queued(self) -> list[PromotionPost]:
        """Return every post still in the ``queued`` state."""

    @abstractmethod
    def find_queued_due(self, now: datetime) -> list[PromotionPost]:
        """Return queued posts that are due at or before *now*."""

    @abstractmethod
    def find_all(self) -> list[PromotionPost]:
        """Return every stored post."""

    @abstractmethod
    def count(self) -> int:
        """Return the total number of stored posts."""

    @abstractmethod
    def count_by_status(self) -> dict[str, int]:
        """Return a mapping of status name to post count."""
