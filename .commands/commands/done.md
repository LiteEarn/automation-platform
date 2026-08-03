# /done

Close the Current Story: verify, record, advance.

## Pre-conditions

- `/review` verdict is **APPROVE** and the PR is merged (or the user confirms).

## Steps

1. **Verify tests**: `python -m pytest tests/ -q` — green on the merged state.
2. **Verify review**: the Review Report exists with verdict APPROVE.
3. **Update roadmap** — `.commands/context/roadmap.md` per its update rules:
   - Story → ✅ DONE, add PR ref + date.
   - If the Epic is complete, mark it ✅ DONE.
   - Promote the next BACKLOG Story to 🔵 READY (new Current Story).
4. **Update metrics** — `.commands/context/metrics.md`: append the Story row
   (PR, branch, tests added, coverage) from a real pytest run.
5. **Final report**: fill `.commands/templates/report.md` (Story Report).
6. **Identify the next Story** using the roadmap's new Current Story.

## Output

- The final Story Report (template `report.md`).
- The next Story (Story-### + title).

## Rules

- Never mark DONE with failing tests or without an APPROVE review.
- The roadmap, not the user, decides the next Story.
