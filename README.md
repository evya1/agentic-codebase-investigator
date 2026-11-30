# Agentic Codebase Investigator

**Investigating Python Bugs with LangGraph**

[![CI](https://github.com/evya1/agentic-codebase-investigator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/evya1/agentic-codebase-investigator/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![LangGraph](https://img.shields.io/badge/built%20with-LangGraph-1C3C3C)](https://github.com/langchain-ai/langgraph)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)

A LangGraph workflow that uses a Graphify code graph and Obsidian notes to choose which lines of a Python project to inspect. It then explains the bug, proposes a patch, and checks the patch with a test command.

[**Quick start**](#quick-start) · [**How it works**](#how-it-works) · [**Evaluation**](docs/EVALUATION.md) · [**Usage**](docs/USAGE.md) · [**Project notes**](docs/PROJECT_NOTES.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/demo/offline-demo-dark.svg">
  <img src="assets/demo/offline-demo-light.svg" width="520" alt="Offline demo result. Bug report: calling foo() twice should return ['baz'] each time. Selected: snippets/foobar.py lines 8 to 10. Root cause: a mutable default argument shared between calls. Patch: replace bar=[] with bar=None and create the list inside. Verified: the check exits 0 after one verify run.">
</picture>

<sub><i>Rendered from the result of <code>uv run python -m codebase_investigator demo</code> at <code>ca79c35</code>. The model replies are scripted, so no API key is needed. Plain-text transcript: <a href="assets/demo/offline-demo.txt">offline-demo.txt</a>.</i></sub>

## Overview

- **In:** a plain-text bug report and a Python codebase. In graph mode, also a [Graphify](https://pypi.org/project/graphifyy/) graph of that codebase and an Obsidian vault built from it.
- **Out:** suspect line ranges, a root-cause explanation, a patch, the verify command's result, a termination reason (`verified`, `exhausted`, `timeout`, `blocked` or `error`), and a Markdown report.

What is implemented:

- **A seven-node [LangGraph state machine](src/codebase_investigator/services/agent/workflow.py)** with a bounded retry from verification back to suspect ranking, and a terminal `finish` node that records why the run stopped.
- **Graph-guided or naive context.** The model sees the code graph and vault notes, or raw source files, before it names suspects.
- **Targeted, confined reading.** Only the suspect line ranges are read, and only inside the target directory: absolute paths, `..` and escaping symlinks are refused ([`path_policy.py`](src/codebase_investigator/services/agent/path_policy.py), [`inspect.py`](src/codebase_investigator/services/agent/nodes/inspect.py)).
- **Patches as data.** A `FILE / FIND / REPLACE` reply is applied only when it matches the file, and the unified diff is recorded ([`fix.py`](src/codebase_investigator/services/agent/nodes/fix.py)).
- **Executable, bounded verification.** A configurable command runs inside the target under `agent.verification_timeout_seconds`; on timeout its process group is stopped ([`verify.py`](src/codebase_investigator/services/agent/nodes/verify.py)).
- **A comparison harness.** Naive and graph-guided strategies run under identical budgets, with traces ([`services/comparison/`](src/codebase_investigator/services/comparison/)).
- **One gatekeeper for every model call,** with rate limits and retries, plus OpenAI-compatible and Anthropic adapters ([`gatekeeper.py`](src/codebase_investigator/shared/gatekeeper.py)).

<a id="tldr"></a><a id="1-the-repo-and-the-bug"></a><a id="5-root-cause--fix"></a>

## Demonstration

The bundled target is a snapshot of [`andela/buggy-python`](https://github.com/andela/buggy-python) at `8870093`, a small package with deliberate bugs. The demo investigates one of them.

| Step | Offline demo run |
|---|---|
| Input | *"Calling snippets.foobar.foo() twice should return ['baz'] each time, but the second call keeps state from the first call."* |
| Target | The fixture under `graph-home/`, copied to `demo-output/` first |
| Selected | `snippets/foobar.py:8-10`, the range the analysis reply named. Only those 3 lines are read. |
| Diagnosis | *"foo() stores state in a mutable default argument. The default list is shared between calls, so the second call returns two values."* |
| Change | Applied to the work copy (diff below) |
| Verification | `foo() == ['baz']` twice: exit 0 after 1 verify run. The same check fails with `AssertionError` on the unpatched fixture. |

```diff
-def foo(bar=[]):
+def foo(bar=None):
+    if bar is None:
+        bar = []
     bar.append("baz")
     return bar
```

The run's node log shows the path through the graph:

```text
KnowledgeLoadNode: loading context
BugAnalysisNode: analyzing bug report
SuspectRankingNode: ranking suspects
CodeInspectionNode: read 3 lines from snippets/foobar.py
RootCauseNode: determining root cause
FixGenerationNode: generating fix
VerificationNode: running tests
```

> [!NOTE]
> This demo exercises the real workflow with scripted model replies. It shows state handling, parsing, patching and verification, not model reasoning. The only model-backed run on record (2026-06-22) did not reach a verified fix; see [Evaluation](docs/EVALUATION.md#3-saved-live-agent-run-2026-06-22).

Three ways in:

1. **Inspect a saved result:** [transcript](assets/demo/offline-demo.txt), [`result.json`](artifacts/runs/phase7-investigation/result.json), [report](reports/bug_analysis.md).
2. **Run the offline demo** (no key): [Quick start](#quick-start).
3. **Run a live investigation** (API key): [Usage → Model-backed run](docs/USAGE.md#model-backed-run).

<a id="2-setup--run"></a>

## Quick start

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). No API key.

```bash
git clone https://github.com/evya1/agentic-codebase-investigator.git
cd agentic-codebase-investigator
uv sync
uv run python -m codebase_investigator demo
```

The command prints the summary shown in the [transcript](assets/demo/offline-demo.txt), ending with:

```text
Patch       applied to the work copy
...
  exit 0 -> PASSED (verify runs: 1)

Outcome
  verified: Verification passed after the agent applied a patch.
```

It writes only to `demo-output/` (git-ignored). Every other command, the configuration and troubleshooting are in [Usage](docs/USAGE.md).

<a id="3-graphify--obsidian"></a><a id="4-agent-workflow"></a><a id="7-architecture-diagrams"></a>

## How it works

```mermaid
flowchart TD
    input([Bug report + target]) --> knowledge
    knowledge["<b>knowledge</b><br/>graph + vault notes<br/>(source files in naive mode)"] --> analysis
    analysis["<b>analysis</b> · model<br/>name suspect line ranges"] --> suspect
    suspect["<b>suspect</b><br/>rank by overlap with the report"] --> inspect
    inspect["<b>inspect</b> · model<br/>read only the suspect lines"] --> rootcause
    rootcause["<b>rootcause</b> · model"] --> fix
    fix["<b>fix</b> · model<br/>apply FIND/REPLACE if it matches"] --> verify
    verify["<b>verify</b><br/>run agent.test_command<br/>with a time limit"]
    verify -- "exit ≠ 0 and budget left" --> suspect
    verify -- "exit 0 · budget used up<br/>timeout · launch error" --> finish
    inspect -. "path denied" .-> finish
    fix -. "path denied" .-> finish
    finish(["<b>finish</b><br/>termination_reason"])
```

- **One compiled graph, not a team of agents.** Four nodes call the model through the gatekeeper. `knowledge`, `suspect`, `verify` and `finish` are plain Python.
- **Two different graphs.** LangGraph's state graph controls the investigation. The Graphify graph describes the target code. In graph mode, the `knowledge` node passes the graph file and vault notes to the analysis prompt as text, and the model names suspect ranges from them.
- **Proposed, applied, verified.** `proposed_fix` is the model's text. `fix_applied` means the `FIND` block matched and the file in `paths.target_codebase` was rewritten. `test_results.passed` means the verify command exited 0. Each step can fail independently.
- **Iteration budget.** `agent.max_iterations` (default 5) caps verify runs. After a failure with budget left, the graph returns to `suspect`, which re-ranks the same suspects, and repeats inspection, diagnosis and fix. Every ending passes through `finish`, which records `termination_reason`: `verified`, `exhausted`, `timeout` (not retried), `blocked` (a denied path; later nodes do not run) or `error`. Reaching `END` is not success, and `fix_applied` is reported separately. [Outcome mapping](src/codebase_investigator/services/agent/outcome.py).

| Part | Source |
|---|---|
| State machine, state schema | [`workflow.py`](src/codebase_investigator/services/agent/workflow.py), [`state.py`](src/codebase_investigator/services/agent/state.py) |
| Nodes | [`services/agent/nodes/`](src/codebase_investigator/services/agent/nodes/) |
| Graphify runner and parser; vault builder | [`services/graph/`](src/codebase_investigator/services/graph/), [`services/vault/`](src/codebase_investigator/services/vault/) |
| Public SDK and CLI | [`sdk/sdk.py`](src/codebase_investigator/sdk/sdk.py), [`__main__.py`](src/codebase_investigator/__main__.py) |
| Architecture docs (C4, ADRs) | [`docs/plan-wiki/`](docs/plan-wiki/Home.md) |

<a id="6-token-efficiency-results"></a>

## Evaluation

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/charts/context-size-dark.svg">
  <img src="assets/charts/context-size-light.svg" width="560" alt="Horizontal stacked bars of retrieved context in tokens. Naive: 102 tokens from __init__.py and foobar.py. Graph-guided: 1,473 tokens from the graph entity list (535), vault index.md (748) and vault hot.md (190).">
</picture>

<sub><i>Context each comparison strategy assembles for the demo bug, measured at <code>ca79c35</code> with tiktoken <code>o200k_base</code>. No model call. Data: <a href="artifacts/evaluations/context-size/results.json">results.json</a>.</i></sub>

| Result (links to evidence) | Run type | Outcome |
|---|---|---|
| [Offline demo](assets/demo/offline-demo.txt) | Scripted model, `ca79c35` | Patch applied to the work copy; check passed |
| [Retrieved context](artifacts/evaluations/context-size/results.json) | No model call, `ca79c35` | Naive 102 vs graph-guided 1,473 tokens |
| [Live agent run](reports/bug_analysis_live.md) | `deepseek-v3.2`, 2026-06-22 | No suspects parsed, no patch, verification failed; 8,512 tokens |

On this six-file target, graph guidance does not reduce context. The graph-guided prompt is about 14 times larger and contains no source code. Whether graph context pays off on larger repositories is an open, untested question.

Earlier versions of this README reported "83% fewer files read" and token savings. Those figures came from a hand-written fixture and from constants in a scripted gatekeeper. [Evaluation](docs/EVALUATION.md#4-earlier-figures-that-are-no-longer-shown) traces each one.

<a id="10-known-limitations--self-review"></a>

## Limitations and scope

- One small target repository and one demonstrated bug. There is no benchmark, and no result generalizes.
- The offline demo uses scripted replies. A model-backed run has not been repeated for this revision.
- The fix node rewrites files in `paths.target_codebase`. Point it at a copy, as the demo does.
- The path policy confines the agent's own reads and writes. It is not a sandbox: the verify command runs with your permissions, and canonical path checks do not cover filesystem races or hard links.
- Timeout cleanup terminates the verify command's process group on Linux/POSIX. Elsewhere only the direct process is stopped.
- A retry re-ranks the existing suspects; it does not repeat the analysis, so a wrong first suspect list cannot recover.
- Suspect ranking uses word overlap with the bug report, not graph centrality.
- `main.py`, the original live runner, overwrites committed reports, charts and vault notes ([details](docs/USAGE.md#mainpy)).

<a id="quality-commands"></a>

## Development

```bash
uv run pytest
uv run ruff check .
uv run mypy src/codebase_investigator --ignore-missing-imports
uv run python scripts/validate_repo.py
```

On 2026-11-30 these passed: 743 tests (no API key needed) and 96.27% coverage against an 85% gate. CI runs the same checks on every push ([workflow](.github/workflows/ci.yml)). See [CONTRIBUTING.md](CONTRIBUTING.md) for the repository's rules.

<a id="documentation"></a><a id="requirement-coverage-spec-8"></a><a id="8-original-extensions"></a><a id="9-ai-use-disclosure"></a><a id="artifact-index"></a><a id="requirement-to-evidence-matrix"></a>

## Credits and documentation

Built by [@evya1](https://github.com/evya1) and [@Us5rName](https://github.com/Us5rName). The target code is [`andela/buggy-python`](https://github.com/andela/buggy-python).

| Document | Contents |
|---|---|
| [Usage](docs/USAGE.md) | Commands, live runs, configuration, troubleshooting |
| [Evaluation](docs/EVALUATION.md) | Every result, its method and evidence; corrected claims |
| [Project notes](docs/PROJECT_NOTES.md) | Target, graph and vault details, extensions, requirement traceability, AI-use disclosure |
| [PRD](docs/PRD.md) · [plan wiki](docs/plan-wiki/Home.md) · [task wiki](docs/todo-wiki/Home.md) | Requirements, architecture, task plan |
| [Reports](reports/README.md) · [Prompt log](docs/PROMPT_LOG.md) | Saved run reports; AI-assisted development log |

This repository does not include a license file.
