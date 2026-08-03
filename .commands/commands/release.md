# /release

Prepare a release for all Stories completed since the last release.

## Steps

1. Read `.commands/context/roadmap.md` — list of ✅ DONE Stories since the last
   release/tag; read `git log <last-tag>..HEAD` for the change surface.
2. Determine the version (SemVer):
   - MAJOR — breaking change
   - MINOR — new feature
   - PATCH — fix/refactor
   - 0.x while pre-MVP
3. Fill `.commands/templates/release.md`: Release Notes, Version, Migration
   Notes, Known Issues.
4. If the user asked for it, tag `v<version>` and push.

## Output

The Release Notes (template `release.md`).

## Rules

- Every item in the notes must trace to a ✅ DONE Story or a commit.
- Never release with failing tests or unmerged Stories.
