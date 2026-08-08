# Report: Story-009 — Publication Rules

**Type:** Implementation / Story

## Summary
Added configurable **publication rules** so that only approved promotions can be
published to Telegram (Story-009). A `PublicationRulesService` evaluates a
promotion against four configurable thresholds/filters: minimum quality score
(from the product's latest `QualityReport`), minimum discount percentage,
allowed stores and allowed categories. The publisher is wired with an optional
`rules` dependency; when enabled, `telegram promo` / `telegram schedule` refuse
non-approved promotions with explicit reasons, leaving the post uncreated. A new
`telegram rules` and `telegram rules-check <id>` CLI surfaces the verdict. Rules
are config-driven via `telegram.rules` (disabled by default, so existing
behavior is unchanged).

## Work performed
- `app/core/config.py` — new `TelegramRulesConfig` (`enabled`,
  `min_quality_score`, `min_discount_percentage`, `allowed_stores`,
  `allowed_categories`) added to `TelegramConfig`.
- `config.yaml` — `telegram.rules` block.
- `app/telegram/models/publication_decision.py` (new) — `PublicationDecision`
  entity (`approved`, `reasons`).
- `app/telegram/services/publication_rules.py` (new) — `PublicationRulesService`
  (constructor-injected rule thresholds) + `PublicationRejectedError` domain
  error.
- `app/telegram/services/publisher.py` — optional `rules` constructor dependency
  plus optional `quality_score` passed through `publish`/`queue_post`;
  `_ensure_approved` gates post creation, raising `PublicationRejectedError`.
- `app/telegram/services/scheduler.py` — `queue` passes `quality_score` through.
- `app/cli.py` — `_build_telegram_service` wires rules from config; helper
  `_load_latest_quality_score`; `telegram promo`/`schedule` evaluate + reject
  with reasons; new `telegram rules` (show config) and `telegram rules-check
  <id>` commands.
- `README.md` — Publication Rules section, inline + commands-list examples,
  config block and folder tree.
- Tests: `tests/test_publication_rules.py` (entity + service), publisher gating
  tests in `tests/test_telegram_publisher.py`, CLI gating in
  `tests/test_telegram_cli.py`.

## Tests
- **Command run:** `python -m pytest tests/ -q` (with coverage:
  `python -m pytest tests/ -q --cov=app --cov-report=term-missing`)
- **Result:** 485 passed (28 added for this Story), 7 warnings (pre-existing
  LegacyAPIWarning pattern); `.coverage` removed.
- **Coverage:** 80% overall (up from 79%); 100% on new modules
  (`app/telegram/services/publication_rules.py`,
  `app/telegram/models/publication_decision.py`).

## Metrics
- Tests added: 28
- Story status: 🟡 IN_PROGRESS

## Next Story
Story-010 — First Commission Validation (Epic 3), from roadmap.md

## Notes / risks
- Rules are **additive**: the new publisher kwarg/service are optional and default
  to "no gating"; out-of-the-box behavior is unchanged.
- A `min_quality_score` rule with no available quality report for the product
  rejects the promotion (cannot confirm the bar) — documented in CLI output.
- Empty `allowed_stores`/`allowed_categories` lists mean "all allowed" (the rule
  is inactive), and a zero minimum is treated as no rule, so the default config
  does not restrict anything.
