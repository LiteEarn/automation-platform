"""Tests for the commission CLI commands."""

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
    cfg = AppConfig(database=DatabaseConfig(path=str(tmp_path / "commission.db")))

    import app.cli as cli_mod
    import app.core.config as config_mod

    monkeypatch.setattr(config_mod, "get_settings", lambda: cfg)
    monkeypatch.setattr(cli_mod, "get_settings", lambda: cfg)
    return cfg


def _seed_product() -> Product:
    return SQLAlchemyProductRepository().save(
        Product(
            title="Commission Product",
            store="amazon",
            product_url="https://www.amazon.com.br/dp/B0TEST",
            hash="commission-seed-hash",
        )
    )


class TestCommissionCli:
    def test_add_records_commission(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()

        result = runner.invoke(
            cli_app,
            ["commission", "add", "amazon", "--product-id", str(product.id), "--amount", "5.50"],
        )

        assert result.exit_code == 0, result.output
        assert "Recorded" in result.output
        assert "amazon" in result.output

    def test_add_with_status_confirmed(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()

        result = runner.invoke(
            cli_app,
            [
                "commission",
                "add",
                "amazon",
                "--product-id",
                str(product.id),
                "--amount",
                "5.50",
                "--status",
                "confirmed",
            ],
        )

        assert result.exit_code == 0, result.output
        assert "confirmed" in result.output

    def test_add_invalid_status_exits(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()

        result = runner.invoke(
            cli_app,
            ["commission", "add", "amazon", "--product-id", str(product.id), "--amount", "1.0",
             "--status", "bogus"],
        )

        assert result.exit_code == 1
        assert "Invalid status" in result.output

    def test_add_dedupes_by_reference(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()
        base = ["commission", "add", "amazon", "--product-id", str(product.id), "--amount", "5.50",
                "--reference", "ref-1"]

        first = runner.invoke(cli_app, base)
        second = runner.invoke(cli_app, base)
        assert first.exit_code == 0
        assert second.exit_code == 0
        assert "commission #1" in first.output
        assert "commission #1" in second.output

    def test_list_empty(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["commission", "list"])

        assert result.exit_code == 0, result.output
        assert "No commissions" in result.output

    def test_list_after_add(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()
        runner.invoke(
            cli_app,
            ["commission", "add", "amazon", "--product-id", str(product.id), "--amount", "5.50"],
        )

        result = runner.invoke(cli_app, ["commission", "list"])

        assert result.exit_code == 0, result.output
        assert "amazon" in result.output
        assert "5.50" in result.output

    def test_status_updates(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()
        runner.invoke(
            cli_app,
            ["commission", "add", "amazon", "--product-id", str(product.id), "--amount", "5.50"],
        )

        result = runner.invoke(cli_app, ["commission", "status", "1", "paid"])

        assert result.exit_code == 0, result.output
        assert "status is now paid" in result.output

    def test_status_missing_id(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["commission", "status", "999", "paid"])

        assert result.exit_code == 1
        assert "not found" in result.output

    def test_stats_summary(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product = _seed_product()
        runner.invoke(
            cli_app,
            ["commission", "add", "amazon", "--product-id", str(product.id), "--amount", "5.50",
             "--status", "confirmed"],
        )

        result = runner.invoke(cli_app, ["commission", "stats"])

        assert result.exit_code == 0, result.output
        assert "Commission Tracker" in result.output
        assert "5.50" in result.output
