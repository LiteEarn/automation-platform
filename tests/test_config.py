"""Tests for the config module."""

import pathlib

from app.core.config import AppConfig, load_config


class TestConfig:
    def test_default_config(self) -> None:
        config = AppConfig()
        assert config.database.path == "storage/promotions.db"
        assert config.logging.level == "INFO"
        assert config.collectors.promobit is True

    def test_load_valid_config(self, tmp_path: pathlib.Path) -> None:
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            "database:\n  path: storage/test.db\n"
            "collectors:\n  promobit: true\n  pelando: false\n  gatry: true\n"
            "logging:\n  level: DEBUG\n",
            encoding="utf-8",
        )
        config = load_config(config_file)
        assert config.database.path == "storage/test.db"
        assert config.logging.level == "DEBUG"
        assert config.collectors.promobit is True
        assert config.collectors.pelando is False
        assert config.collectors.gatry is True

    def test_load_missing_file_returns_default(self, tmp_path: pathlib.Path) -> None:
        config = load_config(tmp_path / "nonexistent.yaml")
        assert config.database.path == "storage/promotions.db"
