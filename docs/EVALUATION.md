# Evaluation

This page lists every result the README shows or used to show, with how it was produced and where its evidence lives. The scope is small: one six-file target repository ([`andela/buggy-python`](https://github.com/andela/buggy-python) at `8870093`) and two of its bugs. Nothing here is a benchmark, and no result generalizes beyond that target.

## Results at a glance

| # | Result | Run type | Model | What was counted | Outcome | Evidence | Version |
|---|---|---|---|---|---|---|---|
| 1 | [Offline workflow demo](#1-offline-workflow-demo) | Deterministic | None (scripted responses) | Patch application and a targeted check | Patch applied to a work copy; check passed after 1 verify run | [`assets/demo/offline-demo.txt`](../assets/demo/offline-demo.txt), [`result.json`](../artifacts/runs/phase7-investigation/result.json) | `ca79c35` |
| 2 | [Retrieved context size](#2-retrieved-context-size) | Deterministic | None (no model call) | Prompt tokens per context source (`o200k_base`) | Naive 102, graph-guided 1,473 | [`artifacts/evaluations/context-size/`](../artifacts/evaluations/context-size/results.json) | `ca79c35` |
| 3 | [Saved live agent run](#3-saved-live-agent-run-2026-06-22) | Live, 2026-06-22 | `deepseek/deepseek-v3.2` via OpenRouter | Provider-reported tokens, whole workflow | 8,512 tokens; no parseable suspects; patch not applied; verification failed | [`reports/bug_analysis_live.md`](../reports/bug_analysis_live.md) | `4300d0b` |
| 4 | [Saved live comparison](#4-earlier-figures-that-are-no-longer-shown) | Live, 2026-06-22 | Same | Tokens of one comparison call per strategy | 803 vs 2,339 or 2,415 (sources disagree) | No saved data | `4300d0b` |
| 5 | [Deterministic comparison](#4-earlier-figures-that-are-no-longer-shown) | Scripted | `phase7-deterministic` | Token constants returned by the scripted gatekeeper | 662 vs 222 (not a measurement) | [`artifacts/runs/phase7-comparison/`](../artifacts/runs/phase7-comparison/reports/comparison.md) | `666865f` |
| 6 | ["83% fewer files read"](#4-earlier-figures-that-are-no-longer-shown) | Hand-written fixture | None (`provider: unavailable`) | `files_read` fields | 12 vs 2 for a fictional `buggy.py` | [`artifacts/manifests/fixture-*.json`](../artifacts/manifests/fixture-001_manifest.json) | `7174dc0` |

Rows 1 and 2 are reproducible at the commit shown. Row 3 is the only model-backed run on record. Rows 4–6 are explained below and are no longer used as evidence.

## 1. Offline workflow demo

**Command:** `uv run python -m codebase_investigator demo` (see [Usage](USAGE.md#offline-demo)).

**Method.** The SDK copies the target into `demo-output/runs/phase7-investigation/target` and runs the real compiled LangGraph workflow ([`workflow.py`](../src/codebase_investigator/services/agent/workflow.py)) on the copy. Every model call goes through the gatekeeper interface, where [`Phase7Gatekeeper`](../src/codebase_investigator/phase7/gatekeeper.py) returns a fixed reply for each node. The verify node then runs a targeted check taken from the two `foo()` assertions in the target's `main.py`:

```text
uv run python -c "from snippets.foobar import foo; assert foo() == ['baz']; assert foo() == ['baz']"
```

**Outcome** (transcript: [`assets/demo/offline-demo.txt`](../assets/demo/offline-demo.txt)):

- Nodes executed in order: knowledge, analysis, suspect, inspect, rootcause, fix, verify. The node log lines in the transcript show this.
- Suspect parsed from the analysis reply: `snippets/foobar.py:8-10`. The inspect node read those 3 lines.
- The `FILE/FIND/REPLACE` reply matched the file, so the fix node applied it to the work copy and recorded a unified diff.
- The check exited 0 after one verify run. The same check fails with `AssertionError` on the unpatched fixture: the second call returns `['baz', 'baz']`.
- The committed fixture under `graph-home/` is unchanged. [`tests/integration/test_offline_demo.py`](../tests/integration/test_offline_demo.py) asserts this.

**What it does not show.** The scripted replies ignore the prompt, so the demo exercises state handling, parsing, file I/O, patching and verification. It does not exercise model reasoning or graph-guided selection quality. The "tokens" in the demo's `bug_analysis.md` are word counts computed by the scripted gatekeeper, not tokenizer output.

## 2. Retrieved context size

**Command:** `uv run python scripts/measure_context.py`, then `uv run python scripts/render_context_chart.py`.

**Method.** Both comparison strategies ([`naive_runner.py`](../src/codebase_investigator/services/comparison/naive_runner.py), [`graph_guided_runner.py`](../src/codebase_investigator/services/comparison/graph_guided_runner.py)) assemble their prompt for the same bug report, same target and same budgets. A recording wrapper captures each prompt at the gatekeeper boundary. No model is called. Tokens are counted with tiktoken `o200k_base`, the fallback encoding of the OpenAI-compatible provider. DeepSeek and other models tokenize differently, so absolute numbers would shift.

| Strategy | Retrieved context | Tokens | Whole prompt |
|---|---|---:|---:|
| Naive | `__init__.py` (54) + `foobar.py` (48) | 102 | 208 |
| Graph-guided | Graph entities and edges (535) + vault `index.md` (748) + vault `hot.md` (190) | 1,473 | 1,580 |

The captured prompts are saved next to the results ([naive](../artifacts/evaluations/context-size/naive_prompt.txt), [graph-guided](../artifacts/evaluations/context-size/graph_guided_prompt.txt)).

**Reading the result.**

- On this target, the graph-guided context is about 14 times larger than the naive one, and it contains no source code: only the ranked entity list, ten edges and two vault notes.
- The naive baseline selects files by matching bug-report words against file names. It finds `foobar.py` here only because the report names it.
- The graph ranking put `snippets_io` first, and `hot.md` focuses on the `io` community. Neither points at the buggy function.
- `hot.md` also carries the post-investigation summary written after the Phase 7 run, which names `foo()`. For this bug the vault therefore leaks the answer, so the graph-guided prompt is not a blind test.

**Untested hypothesis.** Graph context could become smaller than reading files on a large repository, where a naive strategy needs many files. Nothing in this repository measures that.

## 3. Saved live agent run (2026-06-22)

**Run:** `main.py` at `4300d0b`, `deepseek/deepseek-v3.2` through OpenRouter, graph mode. The bug report was the multi-bug text hard-coded in `main.py`.

**What the saved report shows** ([`reports/bug_analysis_live.md`](../reports/bug_analysis_live.md)):

1. The analysis reply contained no `path.py:N-M` reference the parser accepted ("No suspects identified"), so the inspect node read no code.
2. The root-cause text restates the bug report it was given, including two descriptions that do not match the target (next table).
3. The `FIND` blocks did not match the files, so no patch was applied.
4. Verification ran the default `uv run pytest -q` inside the target. Because the target sits inside this repository, pytest used this project's configuration and coverage gate, so the check could not pass. The verify command is now configurable (`agent.test_command`); see [Usage](USAGE.md#configuration).
5. Provider-reported usage: 6,468 input + 2,044 output = 8,512 tokens. The number of verify runs was not recorded; `iterations` was populated only from `ca79c35`.

**The actual bugs in the target** (checked 2026-11-30 with Python 3.12.13):

| File | Code | Observed failure |
|---|---|---|
| `snippets/__init__.py` | All imports except `foo` are commented out | `ImportError: cannot import name 'lambda_array'` when running `main.py` |
| `snippets/loop.py` | `for i in 10:`, plus a `{}` used as a list and `.push` | `TypeError: 'int' object is not iterable` |
| `snippets/io.py` | `!==`, plus `data("loans")`, `sun`, `length` and attribute access on dicts | `SyntaxError` on import |
| `snippets/foobar.py` | Mutable default argument `bar=[]` | The second `foo()` call returns `['baz', 'baz']` |

The earlier README claimed the live run had correctly identified `range("10")` in `loop.py` and `open(filepath, "br")` in `io.py`. Neither line exists; `io.py` opens `'loans.json'` with `'r'`. Mode `"br"` would also be valid in Python 3.12 (binary read), not a `ValueError`.

## 4. Earlier figures that are no longer shown

| Claim | Where it came from | Why it is not used |
|---|---|---|
| "83% fewer files read" | `artifacts/manifests/fixture-naive-001_manifest.json` (12 files) vs `fixture-001_manifest.json` (2), i.e. (12−2)/12 | Hand-written fixtures with `provider: unavailable` and 0 model calls, describing a `buggy.py` that is not in the target. The README at `7174dc0` labeled them as fixtures; `4300d0b` promoted them to a headline. |
| Live comparison 803 vs 2,339 tokens | README at `4300d0b` | No data artifact was saved. The committed chart for the same run shows 2,415. "Files read" compared source files (naive) with vault notes (graph-guided). The naive side read only `__init__.py` because of the filename bug fixed in `ca79c35`. |
| Deterministic comparison 662 vs 222 tokens (−66%) | `artifacts/runs/phase7-comparison/` | `Phase7Gatekeeper._token_counts` returns 620+42 for prompts without graph text and 180+42 with it. These are constants, not measurements. The traces of the same run show 46 vs 1,033 estimated context tokens, the opposite direction. |
| "Savings emerge at larger codebases" | README at `4300d0b` | Never measured; kept above as a hypothesis. |
| "489 tests", "95% coverage", "0 ruff violations" badges | README at `4300d0b` | At `4300d0b`: 737 passed and 1 failed, 96.23% coverage, 4 Ruff violations, and CI runs failing. At `ca79c35`: 743 passed, 96.27% coverage, Ruff clean (measured 2026-11-30). The README now relies on the live CI badge instead of static numbers. |

The three legacy PNG charts stay in [`assets/charts/`](../assets/charts/README.md) as the historical output of `main.py`; they are not part of the current presentation. The saved artifacts above are unchanged.

## Reproduce

```bash
uv sync
uv run python -m codebase_investigator demo                    # row 1
uv run python scripts/measure_context.py      # row 2 (writes artifacts/evaluations/context-size/)
uv run python scripts/render_context_chart.py # chart from row 2
uv run python scripts/render_demo_card.py     # README card from the demo's result.json
```
