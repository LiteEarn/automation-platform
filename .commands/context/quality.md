# Quality — Reference (read-only)

> The 12 quality gates. `/review` checks every gate; code must satisfy all of them.

1. **Contract stability** — public interfaces unchanged or extended additively.
2. **Architecture** — dependency rule respected; new modules in the correct layer.
3. **DI & decoupling** — services receive dependencies via constructor; no hidden singletons.
4. **Test completeness** — every new component tested; edge cases covered; suite green.
5. **Config-driven** — runtime behavior configurable via `config.yaml` + `app/config.py`.
6. **Determinism** — no network/wall-clock in tests; external adapters faked.
7. **Error handling** — failures are explicit and recoverable; no silent `except`.
8. **Performance** — no quadratic patterns; external calls bounded; timeouts/retries.
9. **Security** — no secrets committed or logged; inputs validated.
10. **Backward compatibility** — config/schema changes additive; existing tests pass.
11. **Documentation** — README and roadmap updated.
12. **No regressions** — the full existing suite still passes.

Run the suite: `python -m pytest tests/ -q`.
