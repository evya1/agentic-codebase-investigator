# Coursework Context

This repository was built for Exercise 4 (EX04) of an AI Orchestration course. The task: build a LangGraph agent that uses a code graph (Graphify) and an Obsidian vault to investigate bugs in an unfamiliar codebase, and compare it with a naive approach. The assignment text (`ASSIGNMENT.md`) is kept out of version control.

This page holds the course-facing material that used to sit in the README: the requirement map, the evidence matrix, the extensions, the AI-use disclosure and the self-assessment. Statements were re-checked on 2026-11-30, and corrections are marked. Earlier dated records remain in [`EVIDENCE_MATRIX.md`](EVIDENCE_MATRIX.md) and [`SELF_ASSESSMENT.md`](SELF_ASSESSMENT.md).

## Requirement coverage (assignment §8)

| Requirement | Where it is answered now |
|---|---|
| §8.1 Repository, bug and rationale | README [Demonstration](../README.md#demonstration); [Evaluation §3](EVALUATION.md#3-saved-live-agent-run-2026-06-22) lists all bugs in the target |
| §8.2 Setup and run | README [Quick start](../README.md#quick-start); [Usage](USAGE.md) |
| §8.3 Graphify and Obsidian usage | README [How it works](../README.md#how-it-works); [Graph and vault](#graph-and-vault) below |
| §8.4 Agent workflow | README [How it works](../README.md#how-it-works) |
| §8.5 Root cause and before/after | README [Demonstration](../README.md#demonstration); [`reports/diff_foobar.md`](../reports/diff_foobar.md) |
| §8.6 Token efficiency and cost | [Evaluation](EVALUATION.md) |
| §8.7 Architecture and OOP diagrams | [`docs/plan-wiki/`](plan-wiki/Home.md); target diagrams in [`assets/diagrams/architecture.md`](../assets/diagrams/architecture.md) |
| §8.8 Extensions | [Extensions](#extensions) below |
| §8.9 AI-use disclosure | [AI-use disclosure](#ai-use-disclosure) below |
| §8.10 Known limits and self-assessment | README [Limitations](../README.md#limitations-and-scope); [Self-assessment](#self-assessment) below |

## Target repository

[`andela/buggy-python`](https://github.com/andela/buggy-python), commit `8870093` ([provenance](../artifacts/pre_fix/provenance.json)). It is a small package with several deliberate bugs in `snippets/`, so each investigation can stay narrow and the effect of context selection is easy to inspect. The bugs as they appear in the code are listed in [Evaluation §3](EVALUATION.md#3-saved-live-agent-run-2026-06-22).

*Corrected:* the previous README described `range("10")` in `loop.py` and `open(filepath, "br")` in `io.py`. Neither line exists in the target.

## Graph and vault

Graphify produced two committed graphs of the target:

| Graph | Nodes / edges / communities | Used by |
|---|---|---|
| [`graph-home/graphify-out/graph.json`](../graph-home/graphify-out/graph.json) | 13 / 11 / 3 | Offline demo, context-size measurement |
| [`graph-home/.graphify/repos/andela/buggy-python/graphify-out/graph.json`](../graph-home/.graphify/repos/andela/buggy-python/graphify-out/graph.json) | 15 / 12 / 4 | 2026-06-22 live run |

The vault in [`obsidian/`](../obsidian/index.md) was generated from the 15-node graph:

- `index.md` lists all entities, relationships and communities.
- `hot.md` names the focus community.
- `notes/` holds one note per entity.
- `phase7-*.md` hold the post-investigation notes for the `foo()` fix.

In graph mode the agent's knowledge node reads the graph file and the vault notes as text, bounded by `agent.context_window_tokens` characters each. The comparison runner sends a ranked entity list plus `index.md` and `hot.md`.

## Extensions

**EXT-1: orphan and weak-component detection (FR-7.5).** Finds isolated or under-connected entities: possible dead code or broken import chains.

```python
report = sdk.detect_orphans(graph_data, min_connections=0)
# report.orphan_nodes      entities with degree <= threshold
# report.weak_components   small isolated clusters
```

**EXT-2: patch-impact analysis (FR-7.6).** Breadth-first traversal from changed symbols to everything that depends on them.

```python
report = sdk.analyze_patch_impact(graph_data, ["lambda_array"], max_depth=3)
# report.direct_dependents      depth-1 reverse dependencies
# report.transitive_dependents  depth > 1
# report.impact_paths           paths from each changed symbol
```

The SDK also exposes `detect_weaknesses()` (T4.20). All extensions are covered by tests under `tests/unit/services/analysis/`.

## Requirement-to-evidence matrix

| Req | Summary | Implementation | Tests | Status (2026-11-30) |
|---|---|---|---|---|
| FR-1.x | Graphify integration | `services/graph/` | `tests/unit/services/graph/` | Implemented |
| FR-2.x | Obsidian vault | `services/vault/` | `tests/unit/services/vault/` | Implemented |
| FR-4.x | LangGraph agent | `services/agent/` | `tests/unit/services/agent/`, `tests/integration/test_offline_demo.py` | Implemented; verified offline with scripted replies |
| FR-6.1 | Naive runner | `comparison/naive_runner.py` | `test_naive_runner_bounded.py`, `test_fairness.py` | Implemented; file filter fixed in `48e8898` |
| FR-6.2 | Graph-guided runner | `comparison/graph_guided_runner.py` | `test_fairness.py` | Implemented |
| FR-6.3 | Metrics and report | `comparison/metrics.py`, `signed_metrics.py` | `test_metrics.py`, `test_signed_metrics.py` | Implemented; no savings claim is supported (see [Evaluation](EVALUATION.md)) |
| FR-7.5 | Orphan detection | `analysis/orphan_detector.py` | `test_orphan_detector.py` | Implemented |
| FR-7.6 | Patch-impact analysis | `analysis/patch_impact.py` | `test_patch_impact.py` | Implemented |
| NFR-1 | Coverage ≥ 85% | Full suite | `pytest --cov-fail-under=85` | 96.27% |
| NFR-2 | Ruff = 0 | All sources | `ruff check .` | Clean (was 4 violations at `3a293ac`) |
| NFR-3 | ≤ 150 lines per source file | `src/` | CI step, `validate_repo.py` | Passes |

## Artifact index

| Artifact | Location | Evidence class |
|---|---|---|
| Offline demo transcript | `assets/demo/offline-demo.txt` | Deterministic (scripted model) |
| Offline investigation result | `artifacts/runs/phase7-investigation/result.json`, `reports/bug_analysis.md` | Deterministic (scripted model) |
| Root cause and diff | `reports/root_cause.md`, `reports/diff_foobar.md` | Deterministic (scripted model) |
| Context-size measurement | `artifacts/evaluations/context-size/` | Deterministic (no model call) |
| Live bug analysis | `reports/bug_analysis_live.md` | Live run, 2026-06-22 |
| Live architecture diagrams | `reports/diagrams.md`, `assets/diagrams/architecture.md` | Live run, 2026-06-22 |
| Legacy comparison charts | `assets/charts/*.png` | Live run, 2026-06-22; not used as evidence |
| Deterministic comparison | `artifacts/runs/phase7-comparison/` | Scripted; token figures are constants |
| Fixture manifests | `artifacts/manifests/fixture-*.json` | Hand-written fixtures |
| Graphify graphs | see [Graph and vault](#graph-and-vault) | Real Graphify runs |
| Obsidian vault | `obsidian/` | Generated from the 15-node graph |
| Notebooks | `notebooks/walkthrough.ipynb`, `notebooks/comparison_analysis.ipynb` | Fixture-based walkthroughs |
| Pre-fix provenance | `artifacts/pre_fix/provenance.json` | Fixture metadata |
| Prompt registry | `docs/PROMPTS.md` | Documentation |

## AI-use disclosure

- Implementation was assisted by Claude Code (Claude Sonnet 4.6 for the June 2026 work; Claude Opus 5.5 for the November 2026 documentation pass and fixes).
- The live run used `deepseek/deepseek-v3.2` via OpenRouter on 2026-06-22.
- [`docs/PROMPTS.md`](PROMPTS.md) holds the prompt templates. [`docs/PROMPT_LOG.md`](PROMPT_LOG.md) records the development prompts.
- Test, coverage, lint and validation results are deterministic and need no API key.

## Self-assessment

**Works (verified 2026-11-30):**

- The seven-node LangGraph workflow with its bounded retry, end to end, keylessly (`python -m ex04 demo`).
- Graphify extraction and vault generation from the extracted graph.
- Both comparison strategies, with prompt capture and context measurement.
- Repository gates: tests, coverage, Ruff, mypy, validation and docs sync.

**Limits:**

- The only model-backed agent run (2026-06-22) did not parse suspects, did not apply a patch, and failed verification. *Corrected:* the previous README said it "correctly identified all 3 bugs".
- No result shows token savings from graph guidance. On this target, graph context is larger than the naive context.
- The correctness gate (`comparison/correctness_gate.py`) is tested in isolation, not end to end.
- `main.py` overwrites committed artifacts (see [Usage](USAGE.md#mainpy)).

## Quality commands

```bash
uv run ruff check .
uv run pytest                                  # coverage gate 85% via pyproject addopts
uv run mypy src/ex04 --ignore-missing-imports
uv run python scripts/validate_repo.py         # file size, secrets, boundaries, artifacts
uv run python scripts/check_docs_sync.py       # plan/todo wiki sync
```
