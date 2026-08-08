# Metrics — data store (writable)

> `/done` records metrics here; `/status` reads them. This is the only writable
> context file — it holds data, not rules.

## Totals (verify with the test runner)

- **Total tests:** `python -m pytest tests/ -q --collect-only -q` (last known: 457)
- **Coverage:** `python -m pytest tests/ -q --cov=app --cov-report=term-missing` (last known: 79%)

## Per Story

| Story | PR | Branch | Tests Added | Coverage before → after | Merged |
|-------|----|--------|-------------|--------------------------|--------|
| Story-003 | 814c029..1cbb678 | feature/canonical-url-resolution | 110 | — → 96% | ✅ |
| Story-004 | 9a0b4ad | feature/telegram-publisher | 56 | 72% → 75% | ✅ |
| Story-005 | 8da3131 | feature/promo-scheduler | 14 | 75% → 75% | ✅ |
| Story-006 | 29716e7 | feature/affiliate-link-generator | 16 | 75% → 78% | ✅ |
| Story-007 | 59df017 | feature/commission-tracker | 36 | 78% → 79% | ✅ |
| Story-008 | 94ea0d9 | feature/publication-history | 24 | 79% → 79% | ✅ |

## Trend

- Milestone M1: 311 tests total at the close of Epic 1.

## Rules

- Append a row per Story in `/done`; never overwrite history.
- Keep numbers sourced from an actual `pytest` run, not estimates.
