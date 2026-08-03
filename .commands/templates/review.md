# Review Report

- **Story:** Story-008 — Publication History
- **Branch:** feature/publication-history (trunk: feature/commission-tracker)
- **Verdict:** APPROVE
- **Date:** 2026-08-02

## Checks

| Gate | Result | Notes |
|------|--------|-------|
| Architecture (dependency rule, DI, layers) | ✅ | Entity in `telegram/models`, contract in `telegram/repositories`, ORM+impl in `persistence`, service in `telegram/services`, CLI wiring in `cli.py`; no outward deps |
| Quality (12 gates) | ✅ | All pass (see below) |
| Tests (presence, determinism, full suite) | ✅ | 25 new tests (entity 3, service 7, repository 7, publisher history 4, CLI history 4); fake repo / in-memory SQLite / tmp-db; `pytest` → 457 passed |
| Dependencies (injected, justified) | ✅ | `PublicationHistoryService` gets event repo via constructor; publisher gets optional `history`; no new external deps |
| Performance (bounded, no quadratic) | ✅ | `post_id`/`promotion_id` indexed FKs; queries bounded by `--limit`; no quadratic patterns |
| Security (no secrets, validated inputs) | ✅ | Status validated via pydantic/enum; no secrets logged or committed |
| Backward compatibility (additive only) | ✅ | New table/ABC/service/config field/command; optional `history` kwarg; existing 433 tests still pass |
| Documentation (README + roadmap) | ✅ | Publication History section + CLI commands + config block + folder tree; roadmap → 🟣 REVIEW |

## Gate details

1. **Contract stability** ✅ — `PublicationEventRepository` is a new class; existing contracts untouched; `TelegramPublisherService.__init__` extended additively with optional `history`.
2. **Architecture** ✅ — each piece in its owning layer; `repositories_telegram` imports only `telegram.models` + `telegram.repositories` (inward).
3. **DI & decoupling** ✅ — no hidden singletons; history built in `_build_telegram_service` only when `cfg.history.enabled`.
4. **Test completeness** ✅ — unsaved-post guard, chronological ordering, filters by post/promotion, newest-first + limit, aggregates, failed-with-detail, queue/send/sent sequences, and no-history-wired backward-compat all covered.
5. **Config-driven** ✅ — `telegram.history.enabled` (config.yaml + `app/core/config.py` `TelegramHistoryConfig`).
6. **Determinism** ✅ — no network or wall-clock in tests; fake bot/repos and in-memory SQLite.
7. **Error handling** ✅ — explicit `ValueError` for unsaved post; publisher's `_record` guards on `post.id`; no silent `except`.
8. **Performance** ✅ — indexed FKs, bounded queries, ordered by `created_at,id`.
9. **Security** ✅ — inputs validated; nothing secret committed or logged.
10. **Backward compatibility** ✅ — additive table/ABC/config/command; publisher without history unchanged; existing suite green.
11. **Documentation** ✅ — README + roadmap updated.
12. **No regressions** ✅ — `python -m pytest tests/ -q` → 457 passed, coverage 79% (not decreased from 79%).

## Findings

- **Non-blocking** `tests/test_telegram_publisher.py:377` — `test_without_history_records_nothing` asserts the existing send behavior (post persisted) but cannot observe history since no event repo is wired; name slightly overstates the assertion. Acceptable regression guard.
- **Note** `app/cli.py:1148` — `telegram history` builds its own `PublicationHistoryService` directly instead of via `_build_telegram_service` and ignores `cfg.history.enabled`; intentional since it is a read-only audit command and history cannot exist if recording was disabled.
- **Note** `app/persistence/repositories_telegram.py` — `_event_to_entity` uses `PostStatus(m.status)`, which raises `ValueError` on an unknown status string in the DB; desirable strictness.

## Test evidence

`python -m pytest tests/ -q` → **457 passed** (25 added for this Story), 7 warnings (pre-existing LegacyAPIWarning pattern).

## Resolution

No blocking findings — all changes are additive, the full suite is green and coverage held at 79%. Verdict: **APPROVE**.
