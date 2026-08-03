# /pr

Prepare the Pull Request for the Current Story.

## Steps

1. Read `.commands/context/roadmap.md` — Current Story, Epic, business value.
2. Read `git diff` and the branch commit log.
3. Derive the title: `<type>: Story-### <short summary>` (types: feat/fix/test/docs/refactor/chore).
4. Fill `.commands/templates/pull_request.md`:
   - Summary, Motivation, Architecture changes, Files changed, Tests, Checklist,
     Known limitations, Future work, Business value.
5. Run `python -m pytest tests/ -q` and record the result in the PR's Tests section.
6. If the user asked to open it and `gh` is available, open the PR; otherwise
   present the complete ready-to-submit PR body.

## Output

The complete PR body (or the opened PR URL).

## Rules

- Never include secrets.
- Never include unrelated changes.
- The Tests section must show an actual, passing run.
