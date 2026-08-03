# Standards — Reference (read-only)

> Coding and repository conventions. Commands read this file before implementing or reviewing.

## Code

- **Language**: Python 3.14+.
- **Typing**: use `type` hints everywhere; pydantic v2 models for data.
- **Imports**: stdlib, then third-party, then project; alphabetical within each group.
- **Naming**: snake_case for modules/functions/variables, PascalCase for classes.
- **No dead code**: no commented-out code, no unused imports, no TODOs without a Story reference.
- **Docstrings**: module and public-function docstrings; keep them accurate.

## Modules & layers

- New feature goes into the layer owning its responsibility (router / plugin / core / infrastructure).
- Cross-layer calls only along the dependency rule (see architecture.md).
- External integrations implement a contract defined in `app/plugins/`; the router talks to the contract.

## Config

- Any runtime setting is added to `app/config.py` (pydantic-settings) and `config.yaml`.
- Defaults are safe; secrets are never committed and never logged.
- Config changes are backward-compatible (additive).

## Testing

- Every new module ships tests in `tests/` mirroring the module path.
- Tests are deterministic: no network, no wall-clock dependency, fake the external contract.
- Full suite must pass: `python -m pytest tests/ -q`.

## Logging

- Use Loguru, module-level `logger`. Log at the right level; never log secrets.

## Docs

- Update `README.md` when behavior or usage changes.
- Update `.commands/context/roadmap.md` when a Story's status changes.

## Git

- Branch per Story: `feature/<slug>`.
- Commit messages: `<type>: <summary>` (`feat`, `fix`, `test`, `docs`, `refactor`, `chore`).
