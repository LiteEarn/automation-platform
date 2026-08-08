"""PublicationDecision domain entity.

The outcome of evaluating a promotion (and its product / quality report)
against the configured publication rules (Story-009).
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class PublicationDecision(BaseModel):
    """Result of applying the publication rules to a promotion."""

    approved: bool = Field(description="True when every configured rule passed")
    reasons: list[str] = Field(default_factory=list, description="Reasons the promotion was rejected")
