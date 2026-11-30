"""VerificationNode contract: limit configuration, completed runs and launch errors.

The commands here finish on their own almost instantly; the configured limit
only bounds a regression. Timeout and cleanup behaviour is covered, under an
independent watchdog, in ``test_verify_timeout_cleanup.py``.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import pytest

from codebase_investigator.services.agent.limits import (
    DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
    MAX_VERIFICATION_TIMEOUT_SECONDS,
)
from codebase_investigator.services.agent.nodes.verify import ERROR_KIND_LAUNCH, VerificationNode

QUICK_LIMIT = 30.0
RESULT_KEYS = {
    "command", "returncode", "passed", "failed", "stdout", "stderr", "timed_out",
    "error_kind", "error_message", "timeout_seconds", "duration_seconds", "cleanup_returncode",
}
LAUNCH_CASES = ["missing_executable", "missing_cwd", "cwd_is_file", "empty_command"]


def _py(code: str) -> list[str]:
    """Command running ``code`` with the current interpreter."""
    return [sys.executable, "-c", code]


def _results(command: list[str], cwd: Path | str = ".", state: dict | None = None) -> dict:
    """Run a node with the quick limit and return its ``test_results``."""
    node = VerificationNode(command, cwd, timeout_seconds=QUICK_LIMIT)
    return node(state or {})["test_results"]


def _launch_case(name: str, tmp_path: Path) -> tuple[list[str], Path, dict]:
    """Command, cwd and state that make the named launch fail."""
    not_a_dir = tmp_path / "file.txt"
    not_a_dir.write_text("x", encoding="utf-8")
    return {
        "missing_executable": ([str(tmp_path / "no-such-tool")], tmp_path, {}),
        "missing_cwd": (_py("pass"), tmp_path / "missing", {}),
        "cwd_is_file": (_py("pass"), not_a_dir, {}),
        "empty_command": (_py("pass"), tmp_path, {"test_command": []}),
    }[name]


@pytest.mark.parametrize("value", [0, -1, True, math.nan, math.inf, "5", MAX_VERIFICATION_TIMEOUT_SECONDS + 1])
def test_invalid_timeout_is_rejected_at_construction(value: object) -> None:
    with pytest.raises(ValueError, match="VerificationNode.timeout_seconds"):
        VerificationNode(timeout_seconds=value)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [0.5, 5, MAX_VERIFICATION_TIMEOUT_SECONDS])
def test_valid_timeout_is_stored_as_float(value: float) -> None:
    node = VerificationNode(timeout_seconds=value)
    assert node.timeout_seconds == float(value)
    assert isinstance(node.timeout_seconds, float)


def test_existing_constructor_forms_get_the_finite_default(tmp_path: Path) -> None:
    default, keyword, positional = (
        VerificationNode(), VerificationNode(command=["true"]), VerificationNode(["true"], tmp_path)
    )
    assert default.command == ["uv", "run", "pytest", "-q"] and default.cwd == Path(".")
    assert keyword.command == ["true"] and positional.cwd == tmp_path
    for node in (default, keyword, positional):
        assert node.timeout_seconds == DEFAULT_VERIFICATION_TIMEOUT_SECONDS
        assert math.isfinite(node.timeout_seconds)


def test_positional_node_runs_in_its_cwd(tmp_path: Path) -> None:
    state = VerificationNode(_py("import os; print(os.getcwd())"), tmp_path)({})
    assert state["test_results"]["passed"] is True
    assert Path(state["test_results"]["stdout"].strip()).resolve() == tmp_path.resolve()


def test_quick_success_records_a_completed_run() -> None:
    results = _results(_py("print('ok')"))
    assert set(results) == RESULT_KEYS
    assert results["returncode"] == 0 and results["passed"] is True and results["failed"] == 0
    assert results["timed_out"] is False and results["error_kind"] is None
    assert results["error_message"] == "" and results["cleanup_returncode"] is None
    assert results["timeout_seconds"] == QUICK_LIMIT
    assert 0 <= results["duration_seconds"] < QUICK_LIMIT
    assert results["stdout"].strip() == "ok" and results["stderr"] == ""
    assert json.loads(json.dumps(results)) == results


def test_nonzero_exit_keeps_status_and_output() -> None:
    results = _results(_py("import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"))
    assert results["returncode"] == 3 and results["passed"] is False and results["failed"] == 1
    assert results["error_kind"] is None and results["timed_out"] is False
    assert results["cleanup_returncode"] is None and results["error_message"] == ""
    assert results["stdout"].strip() == "out" and results["stderr"].strip() == "err"


def test_undecodable_output_is_replaced_not_fatal() -> None:
    results = _results(_py("import sys; sys.stdout.buffer.write(b'ok \\xff')"))
    assert results["passed"] is True and results["stdout"] == "ok �"


def _assert_launch_error(results: dict) -> None:
    """Shared expectations for a command that never started."""
    assert results["error_kind"] == ERROR_KIND_LAUNCH and results["error_message"]
    assert results["returncode"] is None and results["passed"] is False and results["failed"] == 1
    assert results["timed_out"] is False and results["cleanup_returncode"] is None
    assert results["stdout"] == "" and results["stderr"] == ""
    assert json.loads(json.dumps(results)) == results


@pytest.mark.parametrize("case", LAUNCH_CASES)
def test_launch_failure_is_reported_not_raised(
    case: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    command, cwd, state = _launch_case(case, tmp_path)
    _assert_launch_error(_results(command, cwd, state))
    assert "could not start" in caplog.text


@pytest.mark.skipif(os.name != "posix", reason="execute permission bits are POSIX-only")
def test_permission_denied_is_a_launch_error(tmp_path: Path) -> None:
    tool = tmp_path / "tool.sh"
    tool.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    tool.chmod(0o644)
    _assert_launch_error(_results([str(tool)], tmp_path))


@pytest.mark.parametrize("outcome", ["pass", "fail", *LAUNCH_CASES])
def test_every_run_counts_exactly_one_iteration(outcome: str, tmp_path: Path) -> None:
    commands = {"pass": _py("pass"), "fail": _py("raise SystemExit(1)")}
    command, cwd, state = (
        (commands[outcome], tmp_path, {}) if outcome in commands else _launch_case(outcome, tmp_path)
    )
    node = VerificationNode(command, cwd, timeout_seconds=QUICK_LIMIT)
    assert node({**state, "iterations": 4})["iterations"] == 5


def test_state_cannot_change_the_limit() -> None:
    state = {"timeout_seconds": 0, "verification_timeout_seconds": math.inf}
    results = _results(_py("pass"), state=state)
    assert results["timeout_seconds"] == QUICK_LIMIT and results["passed"] is True
