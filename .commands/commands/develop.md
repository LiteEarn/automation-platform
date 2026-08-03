# /develop

Implement the Current Story end to end.

## Pre-flight

If the Current Story is unknown, execute `/next` first.

## Steps

1. **Read context** (all four, in order):
   - `.commands/context/roadmap.md` — Current Story + acceptance criteria.
   - `.commands/context/architecture.md` — layer/DI rules.
   - `.commands/context/standards.md` — coding/config/testing conventions.
   - `.commands/context/quality.md` — the 12 gates.
2. **Understand the Story**: extract scope, affected module/layer, config keys,
   contracts to touch, and acceptance criteria.
3. **Branch**: `feature/<story-slug>` from the current trunk.
4. **Implement** following the standards and architecture. Keep the diff focused
   on the Story; do not refactor unrelated code.
5. **Test**: add tests mirroring the module path, then run
   `python -m pytest tests/ -q` — the full suite must pass and coverage must not
   decrease.
6. **Document**: update README.md if behavior/usage changed; set the Story status
   to 🟡 IN_PROGRESS in `.commands/context/roadmap.md`.
7. **Report**: fill `.commands/templates/report.md` (Implementation Report).

## Output

Present the Implementation Report (template `report.md`).

## Rules

- Never ask which Story to implement — read the roadmap.
- Never skip the test step.
- Never touch files outside the Story's scope.
