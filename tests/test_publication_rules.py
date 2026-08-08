"""Tests for PublicationDecision and PublicationRulesService."""

import pytest

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.telegram.models.publication_decision import PublicationDecision
from app.telegram.services.publication_rules import (
    PublicationRejectedError,
    PublicationRulesService,
)


def _promotion(**overrides) -> Promotion:
    defaults = {
        "id": 7,
        "product_id": 3,
        "source": "promobit",
        "promotion_url": "https://promobit.com/ofertas/7",
        "current_price": 99.9,
        "original_price": 199.0,
        "discount_percentage": 50.0,
        "currency": "BRL",
    }
    defaults.update(overrides)
    return Promotion(**defaults)


def _product(**overrides) -> Product:
    defaults = {
        "id": 3,
        "title": "Smartphone Pro",
        "store": "Amazon",
        "product_url": "https://amazon.com.br/dp/B0TEST",
        "category": "electronics",
    }
    defaults.update(overrides)
    return Product(**defaults)


class TestPublicationDecision:
    def test_defaults(self) -> None:
        decision = PublicationDecision(approved=True)
        assert decision.approved is True
        assert decision.reasons == []

    def test_rejected_with_reasons(self) -> None:
        decision = PublicationDecision(approved=False, reasons=["bad", "worse"])
        assert decision.approved is False
        assert decision.reasons == ["bad", "worse"]


class TestPublicationRulesService:
    def test_no_rules_configured_approves(self) -> None:
        rules = PublicationRulesService()
        decision = rules.evaluate(_promotion(), product=_product())
        assert decision.approved is True
        assert decision.reasons == []

    def test_configured_flag(self) -> None:
        assert PublicationRulesService().configured is False
        assert PublicationRulesService(min_discount_percentage=10).configured is True
        assert PublicationRulesService(allowed_stores=["x"]).configured is True
        assert PublicationRulesService(allowed_categories=["y"]).configured is True
        assert PublicationRulesService(min_quality_score=70).configured is True

    def test_min_quality_score_passes(self) -> None:
        rules = PublicationRulesService(min_quality_score=70)
        decision = rules.evaluate(_promotion(), product=None, quality_score=85)
        assert decision.approved
        assert decision.reasons == []

    def test_min_quality_score_rejects_below(self) -> None:
        rules = PublicationRulesService(min_quality_score=70)
        decision = rules.evaluate(_promotion(), product=None, quality_score=50)
        assert not decision.approved
        assert any("quality score" in r for r in decision.reasons)

    def test_min_quality_score_rejects_when_no_score(self) -> None:
        rules = PublicationRulesService(min_quality_score=70)
        decision = rules.evaluate(_promotion())
        assert not decision.approved
        assert any("no quality score" in r for r in decision.reasons)

    def test_min_discount_rejects(self) -> None:
        rules = PublicationRulesService(min_discount_percentage=50)
        decision = rules.evaluate(_promotion(discount_percentage=10))
        assert not decision.approved
        assert any("discount" in r for r in decision.reasons)

    def test_min_discount_rejects_missing_discount(self) -> None:
        rules = PublicationRulesService(min_discount_percentage=10)
        decision = rules.evaluate(_promotion(discount_percentage=None))
        assert not decision.approved
        assert any("no discount" in r for r in decision.reasons)

    def test_min_discount_passes(self) -> None:
        rules = PublicationRulesService(min_discount_percentage=30)
        decision = rules.evaluate(_promotion(discount_percentage=50))
        assert decision.approved

    def test_allowed_stores_rejects(self) -> None:
        rules = PublicationRulesService(allowed_stores=["Magalu"])
        decision = rules.evaluate(_promotion(), product=_product(store="Amazon"))
        assert not decision.approved
        assert any("store" in r for r in decision.reasons)

    def test_allowed_stores_passes(self) -> None:
        rules = PublicationRulesService(allowed_stores=["Amazon"])
        decision = rules.evaluate(_promotion(), product=_product(store="Amazon"))
        assert decision.approved

    def test_allowed_stores_rejects_when_no_product(self) -> None:
        rules = PublicationRulesService(allowed_stores=["Amazon"])
        decision = rules.evaluate(_promotion(), product=None)
        assert not decision.approved
        assert any("store" in r for r in decision.reasons)

    def test_allowed_categories_rejects(self) -> None:
        rules = PublicationRulesService(allowed_categories=["books"])
        decision = rules.evaluate(_promotion(), product=_product(category="electronics"))
        assert not decision.approved
        assert any("category" in r for r in decision.reasons)

    def test_allowed_categories_passes(self) -> None:
        rules = PublicationRulesService(allowed_categories=["electronics"])
        decision = rules.evaluate(_promotion(), product=_product(category="electronics"))
        assert decision.approved

    def test_multiple_reasons_accumulate(self) -> None:
        rules = PublicationRulesService(
            min_discount_percentage=90,
            allowed_stores=["Magalu"],
            allowed_categories=["books"],
        )
        decision = rules.evaluate(_promotion(discount_percentage=10), product=_product())
        assert not decision.approved
        assert len(decision.reasons) >= 2

    def test_approve_raises_when_rejected(self) -> None:
        rules = PublicationRulesService(min_discount_percentage=90)
        with pytest.raises(PublicationRejectedError) as exc:
            rules.approve(_promotion(discount_percentage=10))
        assert exc.value.decision is not None
        assert not exc.value.decision.approved

    def test_approve_does_not_raise_when_approved(self) -> None:
        rules = PublicationRulesService(min_discount_percentage=10)
        rules.approve(_promotion(discount_percentage=50))
