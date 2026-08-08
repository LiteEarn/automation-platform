# Roadmap — SINGLE SOURCE OF TRUTH (read-only except status updates)

> The roadmap decides what gets built. Commands never ask "what should I
> implement?" — they read this file. `/done` is the only writer of status.

## Business goal / MVP

Publish affiliate promotions automatically to Telegram and generate the first
affiliate commission.

## Statuses

- ⬜ `BACKLOG` — not started
- 🔵 `READY` — selected as the next Story to implement (Current Story)
- 🟡 `IN_PROGRESS` — being implemented
- 🔍 `SELF_REVIEW` — implemented, self-review pending
- 🟣 `REVIEW` — under `/review`
- ✅ `DONE` — merged, verified
- 🚫 `BLOCKED` — blocked, reason noted

## Current state

- **Current Epic:** Epic 3 — Monetization MVP
- **Current Story:** Story-009 — Publication Rules (status: 🟡 IN_PROGRESS)
- **Next Story:** Story-010 — First Commission Validation
- **Milestone:** M1 — First Affiliate Commission (Epics 0-3) ⬜ NOT COMPLETE

## Epics

### Epic 0 — Quality Engine ✅ DONE
- Story-001 — Build the Quality Engine (test infra, CI-check, coverage gate, story reports). ✅ DONE
- Story-002 — Embed the Quality Engine in the repo. ✅ DONE

### Epic 1 — Core Platform ✅ DONE
- Story-003 — Canonical URL resolution. ✅ DONE

### Epic 2 — Plugin Architecture ✅ DONE
- No open Stories.

### Epic 3 — Monetization MVP 🔵 IN PROGRESS
- **Story-004 — Telegram Publisher** ✅ DONE (PR 9a0b4ad, 2026-08-02)
  - **Acceptance Criteria:** configured Telegram bot sends a promotion post; command
    `/promo` sends it immediately; `/schedule` queues it; statuses tracked; errors logged.
- **Story-005 — Promo Scheduler** ✅ DONE (PR 8da3131, 2026-08-02)
- **Story-006 — Affiliate Link Generator** ✅ DONE (PR 29716e7, 2026-08-02)
- **Story-007 — Commission Tracker** ✅ DONE (PR 59df017, 2026-08-02)
- **Story-008 — Publication History** ✅ DONE (PR 94ea0d9, 2026-08-02)
- **Story-009 — Publication Rules** 🟡 IN_PROGRESS
- **Story-010 — First Commission Validation** ⬜ BACKLOG

### Epic 4 — Web Console (post-MVP) ⬜ BACKLOG
- Story-011 — Admin dashboard. ⬜ BACKLOG

### Epic 5 — Scaling (post-MVP) ⬜ BACKLOG
- Story-012 — Provider federation / broker. ⬜ BACKLOG

## Blocked

- None currently.

## Roadmap update rules (for `/done`)

1. Move Current Story → ✅ DONE, add PR ref and date.
2. If the Epic has no BACKLOG/READY Stories left, mark the Epic ✅ DONE.
3. Promote the first BACKLOG Story of the current Epic to 🔵 READY (becomes
   the new Current Story). If none, move to the next Epic's first BACKLOG Story.
4. Keep this file minimal and parseable. Nothing else in the repo may define
   "what to build next".
