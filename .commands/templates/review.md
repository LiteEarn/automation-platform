# Review Report: <Story-### — Title>

**Verdict:** <APPROVE / REQUEST CHANGES>
**Branch:** <name>
**Reviewed against:** .commands/context/quality.md (12 gates) and .commands/context/standards.md

## Checks
| Gate | Result | Notes |
|------|--------|-------|
| Architecture (dependency rule, DI) | ✅ / ❌ | |
| Quality (12 gates) | ✅ / ❌ | |
| Tests (presence, determinism, full suite) | ✅ / ❌ | |
| Dependencies (injected, justified) | ✅ / ❌ | |
| Performance (bounded, no quadratic) | ✅ / ❌ | |
| Security (no secrets, validated inputs) | ✅ / ❌ | |
| Backward compatibility (additive only) | ✅ / ❌ | |

## Findings
- **Blocking:** <file:line> <issue>
- **Blocking:** <file:line> <issue>
- **Non-blocking:** <file:line> <suggestion>

## Test evidence
`python -m pytest tests/ -q` → <N passed>

## Resolution
<how blocking findings were fixed, or explicit confirmation to merge>
