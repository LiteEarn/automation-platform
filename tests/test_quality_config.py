"""Tests for the quality configuration."""

import pathlib

from app.core.config import AppConfig, load_config


class TestQualityConfig:
    def test_default_config(self) -> None:
        config = AppConfig()
        assert config.quality.minimum_score == 70.0
        assert config.quality.engine_version == "1.0.0"
        assert round(sum(config.quality.weights.values()), 2) == 100.0

    def test_default_weights_keys(self) -> None:
        config = AppConfig()
        expected = {
            "canonical_url",
            "product_title",
            "price",
            "image",
            "store",
            "category",
            "promotion",
            "duplicate",
            "affiliate_eligibility",
        }
        assert set(config.quality.weights) == expected

    def test_load_valid_config(self, tmp_path: pathlib.Path) -> None:
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            "database:\n  path: storage/test.db\n"
            "quality:\n"
            "  minimum_score: 80\n"
            "  engine_version: '2.0.0'\n"
            "  weights:\n"
            "    canonical_url: 30\n"
            "    product_title: 70\n",
            encoding="utf-8",
        )
        config = load_config(config_file)
        assert config.quality.minimum_score == 80
        assert config.quality.engine_version == "2.0.0"
        assert config.quality.weights["canonical_url"] == 30
        assert config.quality.weights["product_title"] == 70

    def test_partial_quality_config_uses_defaults(self, tmp_path: pathlib.Path) -> None:
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            "database:\n  path: storage/test.db\n"
            "quality:\n  minimum_score: 55\n",
            encoding="utf-8",
        )
        config = load_config(config_file)
        assert config.quality.minimum_score == 55
        assert round(sum(config.quality.weights.values()), 2) == 100.0

    def test_load_missing_file_returns_default(self, tmp_path: pathlib.Path) -> None:
        config = load_config(tmp_path / "nonexistent.yaml")
        assert config.quality.minimum_score == 70.0
