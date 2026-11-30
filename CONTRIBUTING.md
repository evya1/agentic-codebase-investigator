# Contributing

This is a course project. Issues and pull requests are welcome; keep changes small and include the evidence a reviewer needs.

## Set up

```bash
uv sync --all-groups          # Python 3.12; uv is the only supported tool (no pip/venv)
uv run python -m ex04 demo    # sanity check, no API key needed
```

## Before opening a pull request

Run the same gates as CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

```bash
uv run ruff check .
uv run pytest                                  # coverage must stay >= 85%
uv run mypy src/ex04 --ignore-missing-imports
uv run python scripts/validate_repo.py
uv run python scripts/check_docs_sync.py
```

`uv run pre-commit install` runs them automatically on commit.

## House rules

These come from [`CLAUDE.md`](CLAUDE.md) and are enforced by CI or `validate_repo.py`:

- No file under `src/` may exceed 150 lines; split modules instead.
- Business logic lives behind the SDK (`src/ex04/sdk/`); the CLI only parses arguments and prints.
- Every model call goes through the gatekeeper (`src/ex04/shared/gatekeeper.py`).
- Configuration belongs in `config/*.json` or environment variables, never in code.
- Tests must not need an API key. Mock providers or use the scripted gatekeeper in `src/ex04/phase7/`.
- Record AI-assisted work in [`docs/PROMPT_LOG.md`](docs/PROMPT_LOG.md) and bump its revision table. Changes to `docs/PLAN.md` or `docs/TODO.md` must be regenerated into the wikis (`scripts/generate_doc_wikis.py`).

## Evidence

Label results by how they were produced: deterministic, scripted model, live model run, or hand-written fixture. Link the artifact and commit. Do not overwrite committed artifacts to publish a new run; add a new one. [`docs/EVALUATION.md`](docs/EVALUATION.md) shows the expected format.
