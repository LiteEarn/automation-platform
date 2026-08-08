"""Tests for the telegram CLI commands."""

from pathlib import Path

from typer.testing import CliRunner

from app.cli import app as cli_app
from app.core.config import AppConfig, DatabaseConfig, TelegramConfig, TelegramRulesConfig
from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.persistence.database import init_db, reset_engine
from app.persistence.repositories import (
    SQLAlchemyProductRepository,
    SQLAlchemyPromotionRepository,
)

runner = CliRunner()


def _use_tmp_db(monkeypatch, tmp_path: Path, cfg: AppConfig | None = None) -> AppConfig:
    """Point both cli and database get_settings at a temp SQLite file."""
    reset_engine()
    if cfg is None:
        cfg = AppConfig(database=DatabaseConfig(path=str(tmp_path / "telegram.db")))
    else:
        cfg = cfg.model_copy(update={"database": DatabaseConfig(path=str(tmp_path / "telegram.db"))})

    import app.cli as cli_mod
    import app.core.config as config_mod

    monkeypatch.setattr(config_mod, "get_settings", lambda: cfg)
    monkeypatch.setattr(cli_mod, "get_settings", lambda: cfg)
    return cfg


def _seed_product_and_promotion() -> tuple[Product, Promotion]:
    prod_repo = SQLAlchemyProductRepository()
    promo_repo = SQLAlchemyPromotionRepository()

    product = prod_repo.save(
        Product(
            title="CLI Product",
            store="amazon",
            product_url="https://www.amazon.com.br/dp/B0TEST",
            hash="cli-seed-hash",
        )
    )
    promo = promo_repo.save(
        Promotion(
            product_id=product.id,
            source="promobit",
            promotion_url="https://promobit.com/ofertas/1",
            current_price=49.9,
            hash="cli-seed-promo-hash",
        )
    )
    return product, promo


class TestTelegramCli:
    def test_promo_sends_immediately(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])

        assert result.exit_code == 0, result.output
        assert "Sent" in result.output
        assert "post 1" in result.output

    def test_promo_not_found(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "promo", "999"])

        assert result.exit_code == 1
        assert "not found" in result.output

    def test_schedule_queues_post(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(
            cli_app,
            ["telegram", "schedule", str(promo.id), "--at", "2026-12-31 18:00"],
        )

        assert result.exit_code == 0, result.output
        assert "Queued" in result.output
        assert "2026-12-31" in result.output

    def test_schedule_without_at_queues_due_now(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(cli_app, ["telegram", "schedule", str(promo.id)])

        assert result.exit_code == 0, result.output
        assert "Queued" in result.output

    def test_schedule_not_found(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "schedule", "999"])

        assert result.exit_code == 1
        assert "not found" in result.output

    def test_send_due_dispatches_queued(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(cli_app, ["telegram", "schedule", str(promo.id)])
        assert result.exit_code == 0

        result = runner.invoke(cli_app, ["telegram", "send-due"])
        assert result.exit_code == 0, result.output
        assert "Dispatched 1 post(s)" in result.output

    def test_send_due_empty(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "send-due"])
        assert result.exit_code == 0
        assert "No due posts" in result.output

    def test_status_shows_counts(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])
        result = runner.invoke(cli_app, ["telegram", "status"])

        assert result.exit_code == 0, result.output
        assert "Telegram Posts" in result.output
        assert "sent" in result.output

    def test_status_empty(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "status"])

        assert result.exit_code == 0
        assert "Telegram Posts (0)" in result.output

    def test_scheduler_run_dispatches_due_posts(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        runner.invoke(cli_app, ["telegram", "schedule", str(promo.id)])
        result = runner.invoke(cli_app, ["telegram", "scheduler", "run", "--iterations", "1"])

        assert result.exit_code == 0, result.output
        assert "Scheduler finished 1 dispatch tick(s)" in result.output

        status = runner.invoke(cli_app, ["telegram", "status"])
        assert "sent" in status.output

    def test_scheduler_run_interval_override(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(
            cli_app, ["telegram", "scheduler", "run", "--iterations", "1", "--interval", "5"]
        )

        assert result.exit_code == 0, result.output
        assert "every 5s" in result.output
        assert "Scheduler finished 1 dispatch tick(s)" in result.output

    def test_scheduler_run_warns_when_disabled(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "scheduler", "run", "--iterations", "1"])

        assert result.exit_code == 0, result.output
        assert "enabled is false" in result.output

    def test_scheduler_run_honors_config_max_iterations(self, monkeypatch, tmp_path) -> None:
        cfg = _use_tmp_db(monkeypatch, tmp_path)
        cfg.telegram.scheduler.max_iterations = 2
        cfg.telegram.scheduler.interval_seconds = 0
        init_db()

        result = runner.invoke(cli_app, ["telegram", "scheduler", "run"])

        assert result.exit_code == 0, result.output
        assert "Dispatching due posts 2 time(s)" in result.output
        assert "Scheduler finished 2 dispatch tick(s)" in result.output

    def test_scheduler_run_rejects_negative_interval(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "scheduler", "run", "--interval", "-1"])

        assert result.exit_code == 1
        assert "interval_seconds must be >= 0" in result.output

    def test_promo_includes_existing_affiliate_link(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        product, promo = _seed_product_and_promotion()

        from app.affiliate.models.affiliate_link import AffiliateLink
        from app.persistence.repositories_affiliate import SQLAlchemyAffiliateLinkRepository

        SQLAlchemyAffiliateLinkRepository().save(
            AffiliateLink(
                product_id=product.id,
                provider="amazon",
                original_url=product.product_url,
                affiliate_url="https://www.amazon.com.br/dp/B0TEST?tag=cli-test-20",
            )
        )

        result = runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])

        assert result.exit_code == 0, result.output

        from app.persistence.repositories_telegram import SQLAlchemyPostRepository

        post = SQLAlchemyPostRepository().find_by_id(1)
        assert post is not None
        assert '<a href="https://www.amazon.com.br/dp/B0TEST?tag=cli-test-20">Comprar</a>' in post.text


class TestTelegramHistoryCli:
    def test_history_empty(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "history"])

        assert result.exit_code == 0, result.output
        assert "No publication history recorded" in result.output

    def test_history_shows_events_after_publish(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])
        result = runner.invoke(cli_app, ["telegram", "history"])

        assert result.exit_code == 0, result.output
        assert "Publication History" in result.output
        assert "sent" in result.output

    def test_history_by_post(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])
        result = runner.invoke(cli_app, ["telegram", "history", "--post-id", "1"])

        assert result.exit_code == 0, result.output
        assert "post 1" in result.output
        assert "sent" in result.output

    def test_history_by_promotion(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])
        result = runner.invoke(cli_app, ["telegram", "history", "--promotion-id", str(promo.id)])

        assert result.exit_code == 0, result.output
        assert f"promotion {promo.id}" in result.output
        assert "sent" in result.output


def _cfg_with_rules(**rules_overrides) -> AppConfig:
    rules = TelegramRulesConfig(**rules_overrides)
    return AppConfig(telegram=TelegramConfig(rules=rules))


class TestTelegramRulesCli:
    def test_rules_show(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "rules"])

        assert result.exit_code == 0, result.output
        assert "Publication Rules" in result.output

    def test_rules_check_approved(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(cli_app, ["telegram", "rules-check", str(promo.id)])

        assert result.exit_code == 0, result.output
        assert "Approved" in result.output

    def test_rules_check_rejected_store(self, monkeypatch, tmp_path) -> None:
        cfg = _cfg_with_rules(enabled=True, allowed_stores=["Magalu"])
        _use_tmp_db(monkeypatch, tmp_path, cfg=cfg)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(cli_app, ["telegram", "rules-check", str(promo.id)])

        assert result.exit_code == 1, result.output
        assert "Rejected" in result.output
        assert "store" in result.output

    def test_rules_check_not_found(self, monkeypatch, tmp_path) -> None:
        _use_tmp_db(monkeypatch, tmp_path)
        init_db()

        result = runner.invoke(cli_app, ["telegram", "rules-check", "999"])

        assert result.exit_code == 1
        assert "not found" in result.output

    def test_promo_blocked_by_rules(self, monkeypatch, tmp_path) -> None:
        cfg = _cfg_with_rules(enabled=True, min_discount_percentage=80)
        _use_tmp_db(monkeypatch, tmp_path, cfg=cfg)
        init_db()
        _, promo = _seed_product_and_promotion()

        result = runner.invoke(cli_app, ["telegram", "promo", str(promo.id)])

        assert result.exit_code == 1, result.output
        assert "Rejected" in result.output or "rejected" in result.output.lower()
        assert "discount" in result.output.lower()
