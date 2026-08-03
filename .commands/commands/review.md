# /review

Review the Current Story's branch against the 12 quality gates.

## Steps

1. Read `.commands/context/standards.md` and `.commands/context/quality.md`.
2. Read the diff: `git diff main...HEAD` (or the trunk base) and the changed files.
3. Set the Story status to 🟣 REVIEW in `.commands/context/roadmap.md`.
4. Run these reviews:
   - **Architecture** — dependency rule, correct layer, DI, no hidden singletons.
   - **Quality** — all 12 gates in `context/quality.md`.
   - **Tests** — new tests present, deterministic, edge cases, full suite green
     (`python -m pytest tests/ -q`).
   - **Dependency** — dependencies injected; no new external deps without a
     justified Story requirement.
   - **Performance** — no quadratic patterns; external calls bounded; timeouts/retries.
   - **Security** — no secrets committed/logged; inputs validated.
   - **Backward compatibility** — additive changes only; existing tests pass.
5. Fill `.commands/templates/review.md` with findings (`file:line`).
6. If findings are blocking, fix them, re-run tests, re-review. Otherwise approve.

## Output

The Review Report (template `review.md`) with verdict **APPROVE** or
**REQUEST CHANGES**.

## Rules

- Cite every finding by `file:line`.
- Never approve with failing tests.
