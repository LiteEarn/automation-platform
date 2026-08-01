"""Tests for the quality CLI commands."""

from pathlib import Path

from typer.testing import CliRunner

from app.cli import app as cli_app
from app.core.config import AppConfig, DatabaseConfig
from app.domain.entities.product import Product
from app.persistence.database import init_db, reset_engine
from app.persistence.repositories import SQLAlchemyProductRepository

runner = CliRunner()


def _use_tmp_db(monkeypatch, tmp_path: Path) -> AppConfig:
    """Point both cli and database get_settings at a temp SQLite file."""
    reset_engine()
    cfg = AppConfig(database=DatabaseConfig(path=str(tmp_path / "quality.db")))

    import app.cli as cli_mod
    import app.core.config as config_mod

    monkeypatch.setattr(config_mod, "get_settings", lambda: cfg)
    monkeypatch.setattr(cli_mod, "get_settings", lambda: cfg)
    return cfg


def _seed_product(**overrides) -> Product:
    defaults = {
        "title": "Product One",
        "store": "amazon",
        "product_url": "https://www.amazon.com.br/dp/B0TEST",
        "store_url": "https://www.amazon.com.br/dp/B0TEST",
        "category": "Phones",
        "image_url": "",
        "hash": "seed-hash-1",
    }
    defaults.update(overrides)
    return SQLAlchemyProductRepository().save(Product(**defaults))


class TestQualityCli:
    def test_run_validates_products(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _seed_product()

        result = runner.invoke(cli_app, ["quality", "run"])
        assert result.exit_code == 0, result.output
        assert "Products validated" in result.output

    def test_run_empty_db(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["quality", "run"])
        assert result.exit_code == 0
        assert "No products found" in result.output

    def test_run_product_not_found(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["quality", "run", "--product-id", "999"])
        assert result.exit_code == 1
        assert "not found" in result.output

    def test_run_single_product(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        saved = _seed_product()

        result = runner.invoke(cli_app, ["quality", "run", "--product-id", str(saved.id)])
        assert result.exit_code == 0
        assert "Products validated" in result.output

    def test_product_command(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        saved = _seed_product()

        result = runner.invoke(cli_app, ["quality", "product", str(saved.id)])
        assert result.exit_code == 0
        assert "Quality Report" in result.output
        assert "Overall Score" in result.output

    def test_product_command_not_found(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["quality", "product", "999"])
        assert result.exit_code == 1
        assert "not found" in result.output

    def test_stats_empty(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["quality", "stats"])
        assert result.exit_code == 0
        assert "No quality reports" in result.output

    def test_stats_after_run(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _seed_product()

        result = runner.invoke(cli_app, ["quality", "run"])
        assert result.exit_code == 0

        result = runner.invoke(cli_app, ["quality", "stats"])
        assert result.exit_code == 0
        assert "Total Reports" in result.output
        assert "Average Score" in result.output

    def test_report_missing(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["quality", "report", "--product-id", "1"])
        assert result.exit_code == 0
        assert "No quality report" in result.output
