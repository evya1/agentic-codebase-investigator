"""Demo summary lines for non-verified outcomes (presentation of the canonical reason)."""

from __future__ import annotations

from pathlib import Path

import pytest

from codebase_investigator.cli_summary import EXIT_NOT_VERIFIED, exit_code_for, format_demo_summary
from codebase_investigator.shared.types_results import InvestigationResult


@pytest.mark.parametrize(
    ("tests", "reason", "check", "sentence"),
    [
        ({"command": ["x"], "returncode": None, "passed": False, "timed_out": True,
          "error_kind": "timeout", "timeout_seconds": 0.5}, "timeout",
         "timed out after 0.5 s; process group stopped (verify runs: 1)", "exceeded its time limit"),
        ({"command": ["x"], "returncode": None, "passed": False, "timed_out": False,
          "error_kind": "launch_error", "error_message": "No such file"}, "error",
         "could not run: No such file (verify runs: 1)", "execution error"),
        ({}, "blocked", "no verification record (verify runs: 1)", "denied by the path policy"),
        ({"command": ["x"], "returncode": 1, "passed": False}, "exhausted",
         "exit 1 -> FAILED (verify runs: 1)", "attempt budget ran out"),
    ],
)
def test_summary_states_outcome_without_implying_success(
    tests: dict, reason: str, check: str, sentence: str
) -> None:
    result = InvestigationResult(test_results=tests, termination_reason=reason, iterations=1)
    summary = format_demo_summary(result, Path("out"))

    assert check in summary
    assert f"{reason}: " in summary and sentence in summary
    assert "PASSED" not in summary
    assert exit_code_for(result) == EXIT_NOT_VERIFIED


def test_summary_for_passing_check_without_patch() -> None:
    result = InvestigationResult(test_results={"command": ["x"], "returncode": 0, "passed": True},
                                 termination_reason="verified", iterations=1)
    summary = format_demo_summary(result, Path("out"))

    assert "Patch       not applied" in summary
    assert "the agent applied no patch" in summary
    assert exit_code_for(result) == 0
