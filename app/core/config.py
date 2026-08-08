"""Application configuration module.

Loads and validates configuration from config.yaml.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class DatabaseConfig(BaseModel):
    """Database configuration settings."""

    path: str = Field(default="storage/promotions.db", description="SQLite database file path")


class CollectorsConfig(BaseModel):
    """Collector enablement flags."""

    promobit: bool = Field(default=True, description="Enable Promobit collector")
    pelando: bool = Field(default=True, description="Enable Pelando collector")
    gatry: bool = Field(default=True, description="Enable Gatry collector")


class AffiliateProviderConfig(BaseModel):
    """Configuration for a single affiliate provider."""

    enabled: bool = Field(default=True, description="Enable this provider")
    api_key: str = Field(default="", description="API key")
    api_secret: str = Field(default="", description="API secret")
    configuration: dict = Field(default_factory=dict, description="Extra config")


class AffiliateConfig(BaseModel):
    """Affiliate engine configuration."""

    providers: dict[str, AffiliateProviderConfig] = Field(
        default_factory=lambda: {
            "amazon": AffiliateProviderConfig(configuration={"tracking_tag": "autoplatform-20"}),
            "shopee": AffiliateProviderConfig(),
            "mercadolivre": AffiliateProviderConfig(),
            "aliexpress": AffiliateProviderConfig(),
        },
        description="Provider configurations keyed by provider name",
    )
    default_campaign: str = Field(default="", description="Default campaign tag")
    default_sub_id: str = Field(default="", description="Default sub-tracking ID")


class QualityConfig(BaseModel):
    """Quality Engine configuration."""

    minimum_score: float = Field(default=70.0, description="Minimum overall score for a report to pass")
    engine_version: str = Field(default="1.0.0", description="Quality engine version")
    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "canonical_url": 20.0,
            "product_title": 15.0,
            "price": 15.0,
            "image": 10.0,
            "store": 10.0,
            "category": 5.0,
            "promotion": 10.0,
            "duplicate": 10.0,
            "affiliate_eligibility": 5.0,
        },
        description="Validator weights (must sum to 100 for the default set)",
    )


class TelegramHistoryConfig(BaseModel):
    """Publication History audit configuration."""

    enabled: bool = Field(default=True, description="Record publication history events")


class TelegramRulesConfig(BaseModel):
    """Publication Rules configuration (Story-009).

    Only promotions approved by these rules may be published. A value of
    ``0``/empty list disables that individual rule; an empty ``allowed_stores``
    or ``allowed_categories`` means every store/category is permitted.
    """

    enabled: bool = Field(default=True, description="Enforce publication rules")
    min_quality_score: float = Field(
        default=0.0, ge=0.0, le=100.0, description="Minimum quality score to publish (0 = disabled)"
    )
    min_discount_percentage: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Minimum discount percentage to publish (0 = disabled)",
    )
    allowed_stores: list[str] = Field(
        default_factory=list, description="Stores allowed to publish; empty = all"
    )
    allowed_categories: list[str] = Field(
        default_factory=list, description="Categories allowed to publish; empty = all"
    )


class TelegramSchedulerConfig(BaseModel):
    """Promo Scheduler automated dispatch configuration."""

    enabled: bool = Field(default=False, description="Enable the automated dispatch loop")
    interval_seconds: float = Field(default=60.0, description="Seconds between dispatch ticks")
    max_iterations: int | None = Field(default=None, description="Max dispatch ticks; None runs forever")


class CommissionConfig(BaseModel):
    """Commission Tracker configuration."""

    default_currency: str = Field(default="BRL", description="Currency used when recording commissions")


class TelegramConfig(BaseModel):
    """Telegram Publisher configuration."""

    enabled: bool = Field(default=False, description="Enable Telegram publishing")
    bot_token: str = Field(default="", description="Telegram bot token (secret, never committed)")
    chat_id: str = Field(default="", description="Default destination chat/channel id")
    parse_mode: str = Field(default="HTML", description="Telegram parse mode (HTML/Markdown)")
    request_timeout: float = Field(default=15.0, description="HTTP request timeout in seconds")
    max_retries: int = Field(default=3, description="Send retry count for the HTTP bot")
    scheduler: TelegramSchedulerConfig = Field(
        default_factory=TelegramSchedulerConfig,
        description="Automated Promo Scheduler loop settings",
    )
    history: TelegramHistoryConfig = Field(
        default_factory=TelegramHistoryConfig,
        description="Publication History audit settings",
    )
    rules: TelegramRulesConfig = Field(
        default_factory=TelegramRulesConfig,
        description="Publication Rules gating settings (Story-009)",
    )


class LoggingConfig(BaseModel):
    """Logging configuration settings."""

    level: str = Field(default="INFO", description="Log level")


class AppConfig(BaseModel):
    """Root application configuration."""

    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    collectors: CollectorsConfig = Field(default_factory=CollectorsConfig)
    affiliate: AffiliateConfig = Field(default_factory=AffiliateConfig)
    quality: QualityConfig = Field(default_factory=QualityConfig)
    telegram: TelegramConfig = Field(default_factory=TelegramConfig)
    commission: CommissionConfig = Field(default_factory=CommissionConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)


_settings: AppConfig | None = None


def load_config(config_path: str | Path = "config.yaml") -> AppConfig:
    """Load configuration from a YAML file.

    Args:
        config_path: Path to the configuration file.

    Returns:
        Validated application configuration.
    """
    path = Path(config_path)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data: dict[str, Any] = yaml.safe_load(f) or {}
        return AppConfig(**data)
    return AppConfig()


def get_settings() -> AppConfig:
    """Return the global settings singleton, loading if necessary."""
    global _settings  # noqa: PLW0603
    if _settings is None:
        _settings = load_config()
    return _settings
