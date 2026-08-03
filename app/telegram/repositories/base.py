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
from app.telegram.models.publication_event import PublicationEvent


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


class PublicationEventRepository(ABC):
    """Interface for publication history event persistence."""

    @abstractmethod
    def save(self, event: PublicationEvent) -> PublicationEvent:
        """Persist a new event and return it with a generated id."""

    @abstractmethod
    def find_by_post(self, post_id: int) -> list[PublicationEvent]:
        """Return the chronological history for a post."""

    @abstractmethod
    def find_by_promotion(self, promotion_id: int) -> list[PublicationEvent]:
        """Return the chronological history for a promotion."""

    @abstractmethod
    def find_all(self, limit: int | None = None) -> list[PublicationEvent]:
        """Return the most recent events first, optionally limited."""

    @abstractmethod
    def count(self) -> int:
        """Return the total number of recorded events."""

    @abstractmethod
    def count_by_status(self) -> dict[str, int]:
        """Return a mapping of status name to event count."""
