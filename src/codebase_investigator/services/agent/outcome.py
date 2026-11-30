"""Canonical outcome mapping for the investigation workflow.

Every decision about whether the workflow retries, stops, and why it stopped
is made here, from workflow state alone, so the LangGraph routes, the final
``finish`` node and ``AgentService`` cannot disagree:

* ``verification_outcome`` classifies one verify-node record (low-level).
* ``verify_route`` / ``policy_route`` pick the next edge.
* ``resolve_termination`` names the :class:`TerminationReason` and a short
  diagnostic for a terminal state.

Success is never inferred from missing data: a record counts as passed only
when ``passed is True`` and it reports neither a timeout nor an error.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from codebase_investigator.shared.types_outcome import TerminationReason

PASSED, FAILED, TIMED_OUT, ERRORED, MISSING = "passed", "failed", "timeout", "error", "missing"

ROUTE_RETRY, ROUTE_END = "retry", "end"
ROUTE_CONTINUE, ROUTE_BLOCKED = "continue", "blocked"


def verification_outcome(results: object) -> str:
    """Classify a verify-node ``test_results`` record.

    Returns:
        ``"passed"``, ``"failed"``, ``"timeout"``, ``"error"`` or ``"missing"``.
        A record without ``passed is True`` is never ``"passed"``.
    """
    if not isinstance(results, Mapping) or not results:
        return MISSING
    if results.get("timed_out") is True or results.get("error_kind") == "timeout":
        return TIMED_OUT
    if results.get("error_kind"):
        return ERRORED
    if results.get("passed") is True:
        return PASSED
    return FAILED


def attempts(state: Mapping[str, Any]) -> int:
    """Return the number of completed verify runs recorded in state."""
    value = state.get("iterations", 0)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def policy_route(state: Mapping[str, Any]) -> str:
    """Stop the run when a node recorded a path-policy denial."""
    return ROUTE_BLOCKED if state.get("policy_violation") else ROUTE_CONTINUE


def verify_route(state: Mapping[str, Any], max_iterations: int) -> str:
    """Retry only after an ordinary failed check while attempts remain.

    Timeouts and execution errors end the run: repeating an identical command
    that hung or could not start would only repeat the failure.
    """
    if state.get("policy_violation"):
        return ROUTE_END
    failed = verification_outcome(state.get("test_results")) == FAILED
    return ROUTE_RETRY if failed and attempts(state) < max_iterations else ROUTE_END


def resolve_termination(state: Mapping[str, Any], max_iterations: int) -> tuple[TerminationReason, str]:
    """Return the termination reason and a diagnostic for a terminal state.

    Precedence: a policy denial is reported as ``blocked``; otherwise the last
    verification record decides, and success on the final allowed attempt is
    ``verified``, not ``exhausted``.
    """
    violation = state.get("policy_violation")
    if violation:
        return TerminationReason.BLOCKED, _blocked_detail(violation)
    results = state.get("test_results")
    outcome = verification_outcome(results)
    count = attempts(state)
    message = str(results.get("error_message", "")) if isinstance(results, Mapping) else ""
    if outcome == PASSED:
        return TerminationReason.VERIFIED, f"Verification passed on attempt {count} of {max_iterations}."
    if outcome == TIMED_OUT:
        return TerminationReason.TIMEOUT, message or "Verification exceeded its time limit."
    if outcome == ERRORED:
        return TerminationReason.ERROR, message or "Verification could not be executed."
    if outcome == MISSING:
        return TerminationReason.NOT_RUN, "No verification result was recorded."
    if count >= max_iterations:
        return TerminationReason.EXHAUSTED, f"Verification failed on all {count} allowed attempts."
    return TerminationReason.ERROR, (
        f"The workflow stopped after {count} of {max_iterations} attempts without a recorded cause."
    )


def _blocked_detail(violation: object) -> str:
    """Describe a policy denial without any file contents."""
    if not isinstance(violation, Mapping):
        return "A path-policy denial was recorded."
    node, path, reason = (str(violation.get(key, "?")) for key in ("node", "path", "reason"))
    return f"The {node} node refused the path {path!r} ({reason})."
