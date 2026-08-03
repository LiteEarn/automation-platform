"""Tests for the Telegram configuration."""

from app.core.config import AppConfig, TelegramConfig, load_config


class TestTelegramConfig:
    def test_defaults(self) -> None:
        cfg = TelegramConfig()
        assert cfg.enabled is False
        assert cfg.bot_token == ""
        assert cfg.chat_id == ""
        assert cfg.parse_mode == "HTML"
        assert cfg.request_timeout == 15.0
        assert cfg.max_retries == 3

    def test_app_config_has_telegram(self) -> None:
        config = AppConfig()
        assert isinstance(config.telegram, TelegramConfig)
        assert config.telegram.enabled is False

    def test_load_valid_telegram_config(self, tmp_path) -> None:
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            "telegram:\n"
            "  enabled: true\n"
            "  bot_token: secret-token\n"
            "  chat_id: '@my_channel'\n"
            "  parse_mode: Markdown\n"
            "  request_timeout: 30.0\n"
            "  max_retries: 5\n",
            encoding="utf-8",
        )
        config = load_config(config_file)
        assert config.telegram.enabled is True
        assert config.telegram.bot_token == "secret-token"
        assert config.telegram.chat_id == "@my_channel"
        assert config.telegram.parse_mode == "Markdown"
        assert config.telegram.request_timeout == 30.0
        assert config.telegram.max_retries == 5

    def test_partial_yaml_falls_back_to_defaults(self, tmp_path) -> None:
        config_file = tmp_path / "config.yaml"
        config_file.write_text("telegram:\n  enabled: true\n", encoding="utf-8")
        config = load_config(config_file)
        assert config.telegram.enabled is True
        assert config.telegram.bot_token == ""
        assert config.telegram.parse_mode == "HTML"
