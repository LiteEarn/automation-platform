# Report: Story-008 — Publication History

**Type:** Implementation / Story

## Summary
Added an immutable publication history audit log for Telegram posts. Every
lifecycle transition (`queued`, `sending`, `sent`, `failed`) is now recorded
as a `PublicationEvent` in a new `publication_events` table, giving operators
a full audit trail of every publication. The publisher records events through
an optional `PublicationHistoryService`; the new `telegram history` CLI command
shows the recent log or the history of a specific post/promotion. Recording is
config-driven via `telegram.history.enabled`.

## Work performed
- New `app/telegram/models/publication_event.py` — `PublicationEvent` entity
- `app/telegram/repositories/base.py` — `PublicationEventRepository` contract
- `app/persistence/models.py` — `PublicationEventModel` (`publication_events`)
- `app/persistence/repositories_telegram.py` — `SQLAlchemyPublicationEventRepository`
- New `app/telegram/services/publication_history.py` — `PublicationHistoryService`
- `app/telegram/services/publisher.py` — optional `history` dependency records
  queued/sending/sent/failed events (backward compatible, no-op when unset)
- `app/core/config.py` + `config.yaml` — `telegram.history.enabled`
- `app/cli.py` — `telegram history` command + wiring in `_build_telegram_service`
- `README.md` — Publication History section, commands, config block, folder tree
- Tests: `test_publication_history.py` (entity 3 + service 8), 
  `test_publication_history_repository.py` (7), publisher history recording (4),
  CLI history (4)

## Tests
- **Command run:** `python -m pytest tests/ -q`
- **Result:** 457 passed
- **Coverage:** 79%

## Metrics
- Tests added: 24
- Story status: 🟡 IN_PROGRESS (→ 🟣 REVIEW at /review)

## Next Story
Story-008 — Publication History (current); Story-009 — Publication Rules (Epic 3), from roadmap.md

## Notes / risks
- New table is additive; pre-existing dev DBs need recreation or manual
  migration (`create_all` does not ALTER existing tables).
- History events are only recorded when `telegram.history.enabled` is true and
  a recorder is wired (the CLI wires it by default).
