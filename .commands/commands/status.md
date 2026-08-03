# /status

Show project status at a glance.

## Steps

1. Read `.commands/context/roadmap.md` and `.commands/context/metrics.md`.
2. Verify live numbers when feasible:
   - Total tests: `python -m pytest tests/ -q --collect-only -q`
   - Coverage: `python -m pytest tests/ -q --cov=app --cov-report=term-missing`

## Output — exactly these sections

- **Current Epic**
- **Current Story**
- **Completed Stories** (list of ✅)
- **Blocked Stories** (list of 🚫, with reason)
- **Remaining Stories** (count + first few)
- **Business Progress** (milestones reached / MVP status)
- **Technical Progress** (modules implemented, branch state)
- **Coverage**
- **Total Tests**

## Rules

- Output only the sections above; no commentary beyond them.
