"""Agent State — defines LangGraph state schema for the debugging workflow.

Defines the AgentState TypedDict that flows through all agent nodes,
plus re-exports the Suspect dataclass and TokenMetrics for node usage.

## Contract (AgentServiceInterface)

| Component | Type | Phase |
|---|---|---|
| `AgentState` | TypedDict | P4 |
| `Suspect` | dataclass | P4 |

Implementation: **Phase 4** (T4.07)
"""

from __future__ import annotations

from typing import Any, TypedDict

from codebase_investigator.shared.types_metrics import TokenMetrics
from codebase_investigator.shared.types_results import Suspect


class PolicyViolation(TypedDict):
    """A path-policy denial recorded by a node instead of reading or writing.

    Attributes:
        node: Node that refused the operation (``"inspect"`` or ``"fix"``).
        path: The path exactly as the model requested it.
        reason: Short machine-readable code from ``path_policy`` (for example
            ``"absolute"``, ``"traversal"``, ``"outside_root"``).
        message: Human-readable diagnostic. Never contains file contents.
    """

    node: str
    path: str
    reason: str
    message: str


class AgentState(TypedDict, total=False):
    """LangGraph state for the bug investigation workflow.

    This TypedDict flows through all agent nodes. Each node reads
    relevant fields and returns updates via standard LangGraph reduction
    operators (e.g. `operator.add` for lists, last-write-wins for strings).

    Attributes:
        bug_report: The original bug description provided by the user.
        graph_context: Summary of the code graph structure.
        vault_context: Relevant vault notes and navigation results.
        source_context: Raw/source context used by naive mode.
        mode: Investigation route, either "graph" or "naive".
        suspects: Ranked list of suspect code locations.
        inspected_code: Code snippets fetched during inspection.
        files_read: Number of source files read during inspection (for comparison metrics).
        root_cause: Identified root cause of the bug.
        proposed_fix: Suggested code fix to resolve the bug.
        fix_diff: Unified diff of the applied change, when available.
        fix_applied: Whether the proposed fix was successfully applied.
        test_results: Dictionary of test execution results.
        token_usage: Token metrics accumulated during the investigation.
        iterations: Number of verify→fix cycles completed (bounds the retry loop).
        policy_violation: Set when a node refused a model-requested path.
        termination_reason: Why the workflow stopped (see ``outcome.py``).
        termination_detail: Diagnostic for the termination reason (no file contents).
    """

    bug_report: str
    graph_context: str
    vault_context: str
    source_context: str
    mode: str
    suspects: list[Suspect]
    inspected_code: str
    files_read: int
    root_cause: str
    proposed_fix: str
    fix_diff: str
    fix_applied: bool
    test_results: dict[str, Any]
    token_usage: TokenMetrics
    iterations: int
    max_iterations: int
    target_path: str
    test_command: list[str]
    test_cwd: str
    policy_violation: PolicyViolation
    termination_reason: str
    termination_detail: str
