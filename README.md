# Automation Platform

A reusable automation engine for collecting, processing, and distributing promotional data.

## Module 01 — Deals Collector

Collects promotions from multiple Brazilian deal websites, normalizes the data, prevents duplicates, and maintains historical price information.

## Module 03 — Quality Engine

Evaluates the quality of collected **Products** and **Promotions** through independent, pluggable **validators** (Strategy pattern), produces a weighted **overall score (0–100)**, and persists a `quality_reports` record per validated item.

The engine is side-effect free: it **never** generates affiliate links, calls AI services, publishes, filters or deletes data.

```bash
python -m app.cli quality run                # validate all products
python -m app.cli quality run --limit 50     # validate up to 50 products
python -m app.cli quality run --product-id 5 # validate a single product
python -m app.cli quality stats              # aggregate metrics from stored reports
python -m app.cli quality report --product-id 5   # latest stored report
python -m app.cli quality product 5          # validate one product live
```

## Architecture

The project follows **Clean Architecture**, **SOLID principles**, and **Domain-Driven Design** concepts:

- **Domain Layer** — Entities and repository interfaces (no dependencies on outer layers)
- **Persistence Layer** — SQLAlchemy 2 ORM models and repository implementations
- **Services Layer** — Business logic (normalization, deduplication, collection orchestration, canonical URL resolution, quality engine)
- **Collectors Layer** — Pure scraping components (no database access)
- **CLI Layer** — User interface via Typer

## Folder Structure

```
automation-platform/
├── app/
│   ├── collectors/          # Scraping components
│   │   ├── base.py          # RawPromotion & BaseCollector
│   │   ├── promobit.py      # Promobit collector
│   │   ├── pelando.py       # Pelando collector
│   │   └── gatry.py         # Gatry collector
│   ├── domain/
│   │   ├── entities/        # Product & Promotion entities
│   │   └── repositories/    # Abstract repository interfaces
│   ├── services/            # Business logic
│   │   ├── normalization_service.py
│   │   ├── deduplication_service.py
│   │   ├── collector_service.py
│   │   ├── canonical_url_resolver.py   # Canonical URL resolution (STORY-003)
│   │   └── url_resolution_strategies.py # Marketplace-specific strategies
│   ├── telegram/            # Telegram Publisher (Module 04 / STORY-004) + Promo Scheduler (STORY-005)
│   │   ├── models/          # PromotionPost entity + PostStatus + PublicationEvent (STORY-008) + PublicationDecision (STORY-009)
│   │   ├── providers/       # TelegramBot contract, HTTP + fake bots
│   │   ├── repositories/    # Abstract PostRepository + PublicationEventRepository interfaces
│   │   └── services/        # formatter, publisher, scheduler, dispatcher, publication_history (STORY-008), publication_rules (STORY-009)
│   ├── affiliate/           # Affiliate engine (providers, services, repositories)
│   │   ├── models/          # AffiliateLink + AffiliateProgram + AffiliateCommission
│   │   ├── providers/       # AffiliateProvider contract + amazon/shopee/etc.
│   │   ├── repositories/    # Abstract repository interfaces
│   │   └── services/        # AffiliateService, link_generator, commission_tracker, factory, stats
│   ├── quality/             # Quality Engine (Module 03)
│   │   ├── domain/          # QualityReport, QualityStatus, ValidationResult
│   │   ├── validators/      # 9 independent Strategy-pattern checks
│   │   ├── scoring.py       # Weighted, configurable aggregation
│   │   ├── engine.py        # QualityEngine orchestrator
│   │   ├── stats.py         # Run metrics (scores, timings, failures)
│   │   └── repositories/    # Abstract QualityReportRepository interface
│   ├── persistence/         # SQLAlchemy implementation
│   │   ├── database.py      # Engine & session management
│   │   ├── models.py        # ORM models (incl. telegram_posts, affiliate_commissions)
│   │   ├── repositories.py  # Repository implementations
│   │   ├── repositories_quality.py  # QualityReport SQLAlchemy repository
│   │   └── repositories_telegram.py # Telegram post + publication event repositories
│   ├── core/                # Shared utilities
│   │   ├── config.py        # YAML configuration
│   │   ├── logger.py        # Loguru setup
│   │   └── hashing.py       # Deterministic hashing
│   └── cli.py               # Typer CLI
├── storage/                 # SQLite database
├── tests/                   # pytest test suite
├── config.yaml              # Application configuration
└── requirements.txt         # Python dependencies
```

## Canonical URL Resolution

Before a product is persisted, its URL is resolved to the **canonical store URL**
(e.g. `amazon.com.br`, `shopee.com.br`, `mercadolivre.com.br`, `aliexpress.com`).
Deal-aggregator URLs (`promobit.com.br`, `gatry.com`, `pelando.com.br`) are never
stored as the main product URL.

Pipeline:

```
Collector
    ↓
Canonical URL Resolver   ← follows redirects, resolves shorteners, cleans params
    ↓
Normalização
    ↓
Deduplicação
    ↓
Persistência             ← products keep original_url (aggregator) + store_url (canonical)
    ↓
Affiliate Engine         ← generates links exclusively from product.store_url
    ↓
Validation               ← validates canonical URLs only
```

The `CanonicalUrlResolver` supports:

- **Strategy pattern** — marketplace-specific canonicalization
  (`AmazonResolutionStrategy`, `ShopeeResolutionStrategy`,
  `MercadoLivreResolutionStrategy`, `GenericResolutionStrategy`) in
  `url_resolution_strategies.py`.
- **TTL cache** — canonical results are cached (`cache_ttl` seconds) to avoid
  re-resolving the same URL on future collections.
- **Retry policy** — transient HTTP/network failures are retried with
  exponential backoff (`max_retries`, `retry_backoff`).
- **Metrics** — `get_metrics()`/`get_metrics_dict()` expose resolved, failed,
  cached, timeouts, redirect loops, invalid URLs, aggregator URLs and the
  average resolution time.

Resolution failures mark the product as `pending` (empty `store_url`, aggregator
URL kept in `original_url` for traceability) and never interrupt the remaining
items.

## Quality Engine

The `QualityEngine` runs a list of validators against a `Product` (and its most
recent `Promotion`, when available), aggregates the results into a weighted
0–100 score and persists a `QualityReport`.

### Validators

Each validator is an independent class in `app/quality/validators/` that
implements `QualityValidator` and returns a `ValidationResult`
(`score` 0–100, `passed`, `message`, `warnings`, `metadata`). Validators must
never depend on each other.

| Validator                 | Weight | Checks                                                                 |
|---------------------------|-------:|------------------------------------------------------------------------|
| `canonical_url`           |     20 | `store_url` present, http(s), not a deal aggregator or shortener       |
| `product_title`           |     15 | presence, length (10–120), no HTML/placeholder/duplicated spaces       |
| `price`                   |     15 | current > 0, original ≥ current, discount ≤ 95%, currency known        |
| `image`                   |     10 | URL present, https, reachable (network failures degrade to warnings)   |
| `store`                   |     10 | store present and in the known store list                              |
| `category`                |      5 | category present and not generic                                       |
| `promotion`               |     10 | promotion URL valid, status active                                     |
| `duplicate`               |     10 | no duplicate product/promotion by deterministic hash                   |
| `affiliate_eligibility`   |      5 | canonical URL eligible for affiliate generation                        |

### Scoring

`ScoringEngine` applies the configured weights and **renormalises** over the
validators that were applicable, so the maximum score stays 100 even when a
promotion-dependent check is skipped (no promotion data). Non-applicable and
errored validators are recorded as warnings, not issues.

Status thresholds: `excellent ≥ 90`, `good ≥ 75`, `fair ≥ 60`, `poor ≥ 40`,
else `invalid`. A report **passes** when `overall_score ≥ minimum_score`
(default `70`).

### Adding a New Validator

1. Create `app/quality/validators/my_validator.py` subclassing
   `QualityValidator` with a unique `name`.
2. Implement `validate(product, promotion=None) -> ValidationResult`.
3. Register it in `build_default_validators()` in
   `app/quality/validators/__init__.py`.
4. Add a weight under `quality.weights` in `config.yaml`.
5. Add tests in `tests/test_quality_validators.py`.

## Module 04 — Telegram Publisher

Publishes promotion posts to a Telegram bot/channel and tracks each post's
status (`queued`, `sending`, `sent`, `failed`). Command `/promo` sends a
promotion immediately; `/schedule` queues it for a future time; `scheduler run`
automates the background dispatch of due posts.

```bash
python -m app.cli telegram promo 123              # send promotion 123 now
python -m app.cli telegram promo 123 --chat-id "@channel"
python -m app.cli telegram schedule 123 --at "2026-08-02 18:00"  # queue it
python -m app.cli telegram schedule 123           # queue as due-now
python -m app.cli telegram send-due               # dispatch due queued posts
python -m app.cli telegram status                 # tracked statuses
python -m app.cli telegram history                # publication history event log
python -m app.cli telegram history --post-id 3    # history for one post
python -m app.cli telegram history --promotion-id 5  # history for one promotion
python -m app.cli telegram rules-check 5          # preview publication approval (STORY-009)
python -m app.cli telegram rules                 # show configured publication rules
python -m app.cli telegram scheduler run          # automated dispatch loop
python -m app.cli telegram scheduler run --iterations 3 --interval 5
```

- **Contract**: external integration goes through `TelegramBot`
  (`app/telegram/providers/base.py`). `HTTPTelegramBot` calls the Telegram
  Bot API (timeout + retries with backoff); `FakeTelegramBot` is a
  deterministic in-memory implementation used in tests and dry-run mode.
- **Dry-run**: when `telegram.enabled` is false or no bot token is
  configured, the CLI uses `FakeTelegramBot` and logs a warning — it never
  fails on an unconfigured setup.
- **Tracking**: every post is persisted to `telegram_posts` with its status,
  attempt count, sent time and the last error, so `/status` reflects reality.
- **Error handling**: send failures are caught, logged via Loguru and the
  post is marked `failed` with the error message; they never crash the CLI.
- **Affiliate links (STORY-006)**: `telegram promo`/`schedule` embed the
  monetized affiliate URL for the product when one exists (or can be
  generated) via `AffiliateLinkGenerator`, rendering it as a `Comprar` buy
  link in the post. The used affiliate URL is stored on each post. If no
  affiliate link is available the post still sends, linking the deal URL.
- **Promo Scheduler**: `telegram scheduler run` starts the automated dispatch
  loop — it calls `send-due` every `interval_seconds` and continues across
  failing ticks, stopping on `Ctrl+C` (or after `--iterations` ticks). The
  loop is driven by the `telegram.scheduler` config block.
- **Publication History (STORY-008)**: every post lifecycle transition
  (`queued`, `sending`, `sent`, `failed`) is appended to the immutable
  `publication_events` log. `telegram history` shows the recent log or the
  history of a specific post/promotion, giving an audit trail of every
  publication. Recording is toggled by `telegram.history.enabled`.

### Telegram configuration (`config.yaml`)

```yaml
telegram:
  enabled: false          # set true once a bot token is provided
  bot_token: ""           # SECRET: never commit a real token
  chat_id: ""             # default destination chat/channel id
  parse_mode: HTML
  request_timeout: 15.0
  max_retries: 3
  scheduler:
    enabled: false        # automated dispatch loop (Story-005)
    interval_seconds: 60.0
    max_iterations: null  # null = run until interrupted
  history:
    enabled: true         # record publication history events (Story-008)
  rules:
    enabled: true         # enforce publication rules (Story-009)
    min_quality_score: 0  # only publish promotions at/above this score
    min_discount_percentage: 0  # only publish at/above this discount%
    allowed_stores: []    # empty = all stores allowed
    allowed_categories: []  # empty = all categories allowed
```

- **Publication Rules (STORY-009)**: only promotions approved against the
  configurable rules may be published. Rules: minimum quality score (from the
  product's latest `QualityReport`), minimum discount percentage, allowed
  stores and allowed categories (empty lists mean "any"). When a promotion
  fails the rules, `telegram promo` / `telegram schedule` refuse it with the
  reasons; `telegram rules-check <id>` previews the verdict. Gating is disabled
  by default (all rule thresholds empty) and toggled via `telegram.rules.enabled`.

## Module 05 — Commission Tracker

Records affiliate commissions (the MVP's "first commission") and reports what
has been earned. A commission is tied to the affiliate link that drove it and
optionally to the promotion / Telegram post. Recording is idempotent by
provider `--reference`; statuses track the lifecycle
(`pending`, `confirmed`, `paid`, `voided`).

```bash
python -m app.cli commission add amazon --product-id 123 --amount 5.50
python -m app.cli commission add amazon --product-id 123 --amount 5.50 --status confirmed
python -m app.cli commission list                # optionally --provider / --status
python -m app.cli commission status 1 paid       # transition status
python -m app.cli commission stats               # counts by status + confirmed/paid total
```

- **Persistence**: commissions are stored in `affiliate_commissions` with FKs
  to the affiliate link, product, promotion and Telegram post where known.
- **Idempotency**: passing the same `--reference` twice returns the existing
  record instead of creating a duplicate.
- **Configuration**: the default currency comes from the `commission`
  config block (`default_currency`).

## Installation

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

pip install -r requirements.txt
```

## Configuration

Edit `config.yaml`:

```yaml
database:
  path: storage/promotions.db

collectors:
  promobit: true
  pelando: true
  gatry: true

quality:
  minimum_score: 70          # minimum overall score for a report to pass
  engine_version: "1.0.0"
  weights:
    canonical_url: 20
    product_title: 15
    price: 15
    image: 10
    store: 10
    category: 5
    promotion: 10
    duplicate: 10
    affiliate_eligibility: 5

telegram:
  enabled: false              # set true once a bot token is provided
  bot_token: ""               # SECRET: never commit a real token
  chat_id: ""                 # default destination chat/channel id
  parse_mode: HTML
  request_timeout: 15.0
  max_retries: 3
  scheduler:
    enabled: false            # automated dispatch loop (Story-005)
    interval_seconds: 60.0
    max_iterations: null      # null = run until interrupted
  history:
    enabled: true             # record publication history events (Story-008)

commission:
  default_currency: "BRL"     # currency for recorded commissions (Story-007)

logging:
  level: INFO
```

## CLI Commands

```bash
# Run all enabled collectors
python -m app.cli collect

# Show database statistics
python -m app.cli stats

# List stored products
python -m app.cli products

# List recent promotions
python -m app.cli promotions

# Show promotions by source
python -m app.cli sources

# Clean expired data
python -m app.cli clean

# Quality Engine
python -m app.cli quality run
python -m app.cli quality run --limit 50
python -m app.cli quality run --product-id 5
python -m app.cli quality stats
python -m app.cli quality report --product-id 5
python -m app.cli quality product 5

# Telegram Publisher
python -m app.cli telegram promo 123
python -m app.cli telegram schedule 123 --at "2026-08-02 18:00"
python -m app.cli telegram send-due
python -m app.cli telegram status
python -m app.cli telegram rules            # show configured publication rules
python -m app.cli telegram rules-check 123 # preview publication approval

# Promo Scheduler
python -m app.cli telegram scheduler run
python -m app.cli telegram scheduler run --iterations 3 --interval 5

# Commission Tracker
python -m app.cli commission add amazon --product-id 123 --amount 5.50
python -m app.cli commission list
python -m app.cli commission status 1 paid
python -m app.cli commission stats
```

## How to Create a New Collector

1. Create a new file in `app/collectors/` (e.g., `my_collector.py`)
2. Subclass `BaseCollector` from `app.collectors.base`
3. Implement the `collect()` method returning `list[RawPromotion]`
4. Register the collector in `app/services/collector_service.py`

```python
from app.collectors.base import BaseCollector, RawPromotion

class MyCollector(BaseCollector):
    def __init__(self):
        super().__init__(name="my_source")

    def collect(self) -> list[RawPromotion]:
        # Scrape and return raw promotions
        return [...]
```

## Testing

```bash
python -m pytest tests/ -v
```

## Tech Stack

- Python 3.13+
- requests, beautifulsoup4, lxml
- pydantic v2, SQLAlchemy 2
- SQLite, typer, rich, loguru
- pytest, pytest-cov
#   a u t o m a t i o n - p l a t f o r m  
 