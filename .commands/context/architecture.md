# Architecture — Reference (read-only)

> Reference for implementing Stories. Commands read this file; nothing here is duplicated in a command.

## Repo architecture

- **Monorepo, single Python package** named after the product: `automation-platform`.
- Package module layout:
  - `app/cli.py` — CLI entry point (Typer).
  - `app/config.py` — typed settings, read from `config.yaml` via pydantic-settings.
  - `app/settings.py` — application-settings mapping.
  - `app/routers/` — feature modules (telegram, affiliates, promotions, budget, etc.).
  - `app/plugins/` — provider/plugin implementations and their base contracts.
  - `app/core/` — domain logic, models, schemas, services.
  - `app/infrastructure/` — external adapters, database, config, repositories.
  - `app/events/` — event sourcing / domain events.
  - `app/monitoring/` — observability, metrics, health.
  - `tests/` — pytest suite.
- **Dependency rule**: code points inward. `routers` → `plugins`/`core` → `infrastructure`. Never depend outward or on implementation details of another layer.
- **Dependency injection**: services receive their dependencies via constructors. No hidden globals, no ambient singletons, no service locator.
- **Contracts**: every external integration goes through an abstract contract in `app/plugins/` (provider base classes). Replacements are implementations of the same contract.
- **Config-driven**: everything behavior-relevant is configurable through `config.yaml` + `app/config.py`. Secrets never live in the repo.
- **Modular evolution**: a new feature is a new router/plugin module plus its tests; it must not require touching unrelated modules.

## Business goal / MVP (unchanged)

Publish affiliate promotions automatically to Telegram and generate the first
affiliate commission. Epics 0-3 implement this; Epics 4+ are post-MVP.

## Rules for new code

1. New feature = new module under its layer, wired through DI and config.
2. Never break existing contracts. Extend additively.
3. Keep external calls behind contracts so tests can fake them deterministically.
4. Events flow through the events layer; side effects belong to consumers, not producers.
