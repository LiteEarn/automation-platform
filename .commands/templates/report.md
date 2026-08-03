# Report: Story-007 — Commission Tracker

**Type:** Implementation / Story

## Summary
Added a Commission Tracker that records affiliate commissions (the MVP's "first
commission") and reports what has been earned. Commissions are persisted to a
new `affiliate_commissions` table tied to the affiliate link, product, promotion
and Telegram post where known; recording is idempotent by provider reference and
statuses track the lifecycle (`pending`, `confirmed`, `paid`, `voided`). New
`commission` CLI commands (`add`, `list`, `status`, `stats`) let operators
record and report earnings.

## Work performed
- New `app/affiliate/models/affiliate_commission.py` — `AffiliateCommission` +
  `CommissionStatus`
- `app/affiliate/repositories/base.py` — `AffiliateCommissionRepository` contract
- `app/persistence/models.py` — `AffiliateCommissionModel` (`affiliate_commissions`)
- `app/persistence/repositories_affiliate.py` — `SQLAlchemyAffiliateCommissionRepository`
- New `app/affiliate/services/commission_tracker.py` — `CommissionTracker` service
- `app/core/config.py` + `config.yaml` — `commission.default_currency`
- `app/cli.py` — `commission` group (`add`/`list`/`status`/`stats`) + `_build_commission_service`
- `README.md` — Module 05 section, CLI commands, config block, folder tree
- Tests: `test_commission_entities.py` (4), `test_commission_tracker.py` (12),
  `test_commission_repository.py` (13), `test_commission_cli.py` (9)

## Tests
- **Command run:** `python -m pytest tests/ -q`
- **Result:** 433 passed
- **Coverage:** 79%

## Metrics
- Tests added: 36
- Story status: 🟡 IN_PROGRESS (→ 🟣 REVIEW at /review)

## Next Story
Story-007 — Commission Tracker (current); Story-008 — Admin dashboard (Epic 4, post-MVP), from roadmap.md

## Notes / risks
- `session.query(...).get()` emits the same SQLAlchemy legacy warning already
  present across the existing repositories (consistent codebase pattern).
- New table is additive; pre-existing dev DBs need recreation or manual
  migration (`create_all` does not ALTER existing tables).
