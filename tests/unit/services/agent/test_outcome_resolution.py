"""Unit tests for the canonical outcome mapping (services/agent/outcome.py)."""

from __future__ import annotations

import pytest

from codebase_investigator.services.agent import outcome
from codebase_investigator.services.agent.nodes.finish import FinishNode
from codebase_investigator.shared.types_outcome import (
    VERIFICATION_STATUS_BY_REASON,
    TerminationReason,
    outcome_sentence,
    parse_reason,
)

PASS = {"passed": True, "failed": 0, "returncode": 0, "timed_out": False, "error_kind": None}
FAIL = {"passed": False, "failed": 1, "returncode": 1, "timed_out": False, "error_kind": None}
TIMEOUT = {"passed": False, "failed": 1, "returncode": None, "timed_out": True,
           "error_kind": "timeout", "error_message": "exceeded 0.5 s"}
LAUNCH = {"passed": False, "failed": 1, "returncode": None, "timed_out": False,
          "error_kind": "launch_error", "error_message": "No such file"}
VIOLATION = {"node": "fix", "path": "../x.py", "reason": "traversal", "message": "denied"}


@pytest.mark.parametrize(
    ("record", "expected"),
    [(PASS, "passed"), (FAIL, "failed"), (TIMEOUT, "timeout"), (LAUNCH, "error"),
     ({}, "missing"), (None, "missing"), ("passed", "missing"),
     ({"failed": 0}, "failed"), ({"passed": "yes"}, "failed"), ({"timed_out": True, "passed": True}, "timeout")],
)
def test_verification_outcome_never_infers_success(record: object, expected: str) -> None:
    assert outcome.verification_outcome(record) == expected


@pytest.mark.parametrize(
    ("state", "route"),
    [({"test_results": FAIL, "iterations": 1}, "retry"),
     ({"test_results": FAIL, "iterations": 3}, "end"),
     ({"test_results": PASS, "iterations": 1}, "end"),
     ({"test_results": TIMEOUT, "iterations": 1}, "end"),
     ({"test_results": LAUNCH, "iterations": 1}, "end"),
     ({"test_results": FAIL, "iterations": 1, "policy_violation": VIOLATION}, "end"),
     ({"test_results": {"failed": 0}, "iterations": 0}, "retry")],
)
def test_verify_route(state: dict, route: str) -> None:
    assert outcome.verify_route(state, max_iterations=3) == route


def test_policy_route() -> None:
    assert outcome.policy_route({"policy_violation": VIOLATION}) == "blocked"
    assert outcome.policy_route({}) == "continue"


@pytest.mark.parametrize(
    ("state", "reason"),
    [({"test_results": PASS, "iterations": 3}, TerminationReason.VERIFIED),
     ({"test_results": FAIL, "iterations": 3}, TerminationReason.EXHAUSTED),
     ({"test_results": TIMEOUT, "iterations": 1}, TerminationReason.TIMEOUT),
     ({"test_results": LAUNCH, "iterations": 1}, TerminationReason.ERROR),
     ({"test_results": PASS, "iterations": 1, "policy_violation": VIOLATION}, TerminationReason.BLOCKED),
     ({}, TerminationReason.NOT_RUN),
     ({"test_results": {"failed": 0}, "iterations": 3}, TerminationReason.EXHAUSTED),
     ({"test_results": FAIL, "iterations": 1}, TerminationReason.ERROR),
     ({"test_results": FAIL, "iterations": True}, TerminationReason.ERROR)],
)
def test_resolve_termination(state: dict, reason: TerminationReason) -> None:
    assert outcome.resolve_termination(state, max_iterations=3)[0] is reason


def test_success_on_last_attempt_beats_exhaustion() -> None:
    reason, detail = outcome.resolve_termination({"test_results": PASS, "iterations": 3}, 3)
    assert reason is TerminationReason.VERIFIED
    assert "attempt 3 of 3" in detail


def test_details_carry_diagnostics_without_file_contents() -> None:
    assert outcome.resolve_termination({"test_results": TIMEOUT}, 3)[1] == "exceeded 0.5 s"
    assert outcome.resolve_termination({"test_results": LAUNCH}, 3)[1] == "No such file"
    detail = outcome.resolve_termination({"policy_violation": VIOLATION}, 3)[1]
    assert "fix" in detail and "'../x.py'" in detail and "traversal" in detail
    assert "denied" not in detail
    assert outcome.resolve_termination({"policy_violation": "x"}, 3)[1]


def test_finish_node_records_reason() -> None:
    state = FinishNode(max_iterations=2)({"test_results": FAIL, "iterations": 2})
    assert state["termination_reason"] == "exhausted"
    assert "2 allowed attempts" in state["termination_detail"]


def test_parse_reason_treats_unknown_or_missing_as_not_run() -> None:
    assert parse_reason("timeout") is TerminationReason.TIMEOUT
    assert parse_reason(None) is TerminationReason.NOT_RUN
    assert parse_reason("pass") is TerminationReason.NOT_RUN


def test_verification_status_mapping_uses_existing_vocabulary() -> None:
    assert set(VERIFICATION_STATUS_BY_REASON) == set(TerminationReason)
    assert set(VERIFICATION_STATUS_BY_REASON.values()) <= {"unverified", "verified", "rejected", "blocked"}
    assert VERIFICATION_STATUS_BY_REASON[TerminationReason.TIMEOUT] == "unverified"


def test_outcome_sentence_separates_passing_from_patching() -> None:
    no_patch = outcome_sentence("verified", fix_applied=False)
    assert "applied no patch" in no_patch and "does not show" in no_patch
    assert outcome_sentence("verified", fix_applied=True).startswith("Verification passed after")
    assert "applied a patch" in outcome_sentence("timeout", fix_applied=True, detail="d")
    assert outcome_sentence("bogus", fix_applied=False).startswith("Verification did not run")
