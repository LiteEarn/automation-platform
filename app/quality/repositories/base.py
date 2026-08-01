"""Abstract repository interface for quality reports.

Following the Dependency Inversion Principle, higher layers depend on this
abstraction while the persistence layer provides a concrete implementation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from app.quality.domain.quality_report import QualityReport


class QualityReportRepository(ABC):
    """Interface for quality report persistence."""

    @abstractmethod
    def save(self, report: QualityReport) -> QualityReport:
        """Persist a new report and return it with a generated id."""

    @abstractmethod
    def find_by_product(self, product_id: int, limit: int = 5) -> list[QualityReport]:
        """Return the most recent reports for a product."""

    @abstractmethod
    def find_latest(self, limit: int = 50) -> list[QualityReport]:
        """Return the most recent reports."""

    @abstractmethod
    def find_all(self) -> list[QualityReport]:
        """Return every stored report."""

    @abstractmethod
    def count(self) -> int:
        """Return the total number of stored reports."""

    @abstractmethod
    def count_by_status(self) -> dict[str, int]:
        """Return a mapping of status name to report count."""

    @abstractmethod
    def find_latest_by_product(self, product_id: int) -> Optional[QualityReport]:
        """Return the single latest report for a product, or ``None``."""
