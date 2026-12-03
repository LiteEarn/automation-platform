"""Tests for the quality scoring engine."""

import pytest

from app.quality.domain.validation import ValidationResult
from app.quality.scoring import DEFAULT_WEIGHTS, ScoringEngine


def _res(validator: str, score: float, applicable: bool = True) -> ValidationResult:
    return ValidationResult(
        validator=validator,
        score=score,
        passed=score >= 50 and applicable,
        applicable=applicable,
    )


class TestScoringEngine:
    def test_all_perfect(self) -> None:
        engine = ScoringEngine()
        results = [_res(name, 100) for name in DEFAULT_WEIGHTS]
        assert engine.score(results) == 100.0

    def test_weighted_average(self) -> None:
        engine = ScoringEngine({"a": 60, "b": 40})
        results = [_res("a", 100), _res("b", 50)]
        assert engine.score(results) == 80.0

    def test_non_applicable_renormalized(self) -> None:
        engine = ScoringEngine({"a": 60, "b": 40})
        results = [_res("a", 100), _res("b", 0, applicable=False)]
        assert engine.score(results) == 100.0

    def test_all_non_applicable_returns_zero(self) -> None:
        engine = ScoringEngine()
        results = [_res("a", 100, applicable=False)]
        assert engine.score(results) == 0.0

    def test_empty_results_returns_zero(self) -> None:
        assert ScoringEngine().score([]) == 0.0

    def test_missing_weight_defaults_to_one(self) -> None:
        engine = ScoringEngine({"a": 100})
        results = [_res("a", 100), _res("unknown", 50)]
        assert engine.score(results) == round(10050 / 101, 2)

    def test_partial_credit(self) -> None:
        engine = ScoringEngine({"a": 50, "b": 50})
        results = [_res("a", 100), _res("b", 0)]
        assert engine.score(results) == 50.0

    def test_rejects_empty_weights(self) -> None:
        with pytest.raises(ValueError):
            ScoringEngine({})

    def test_rejects_negative_weight(self) -> None:
        with pytest.raises(ValueError):
            ScoringEngine({"a": -1})

    def test_default_weights_sum_to_100(self) -> None:
        assert round(sum(DEFAULT_WEIGHTS.values()), 2) == 100.0

    def test_weights_returns_copy(self) -> None:
        engine = ScoringEngine({"a": 10})
        engine.weights["a"] = 999
        assert engine.weights["a"] == 10
