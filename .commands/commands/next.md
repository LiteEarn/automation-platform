# /next

Determine the Story to implement. Never ask the user which one.

## Steps

1. Read `.commands/context/roadmap.md` (single source of truth).
2. Find the **Current Story** row (status 🔵 READY).
3. If the row is empty or the Story is ✅ DONE, apply the roadmap's `/done` rules
   (steps 2-3) to select the next one.
4. Read the Story's acceptance criteria and note its Epic and dependencies.

## Output — exactly this shape, nothing else

- **Current Epic:** <name>
- **Current Story:** <Story-### + title>
- **Business Goal:** <MVP goal, from roadmap.md>
- **Dependencies:** <list, or "none">
- **Acceptance Criteria:** <list from the Story spec>

## Rules

- Output only the fields above.
- Never ask the user which Story to implement — the roadmap decides.
