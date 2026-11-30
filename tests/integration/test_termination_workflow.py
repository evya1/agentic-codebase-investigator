"""End-to-end termination outcomes of the real LangGraph workflow (keyless).

Each test runs the compiled workflow through ``AgentService`` with a scripted
gatekeeper and a real verify subprocess (``sys.executable``), then checks the
termination reason, attempt count and which nodes ran.
"""

from __future__ import annotations

from pathlib import Path

from codebase_investigator.services.agent.service import AgentService
from codebase_investigator.shared.types_results import InvestigationResult
from tests.mocks.scripted_gatekeeper import (
    CHECK_FIXED,
    ScriptedGatekeeper,
    fail_then_pass,
    make_target,
    python_check,
)


def _run(target: Path, gatekeeper: ScriptedGatekeeper, command: list[str], **kwargs: object) -> InvestigationResult:
    service = AgentService(target, gatekeeper=gatekeeper, provider="scripted", test_command=command, **kwargs)
    return service.investigate("value() should return 2")


def test_verified_after_applied_patch(tmp_path: Path) -> None:
    result = _run(make_target(tmp_path), ScriptedGatekeeper(), CHECK_FIXED)

    assert result.termination_reason == "verified"
    assert result.verification_status == "verified"
    assert result.fix_applied is True
    assert result.iterations == 1
    assert "app.py:before" in result.fix_diff


def test_failure_then_success_retries_and_verifies(tmp_path: Path) -> None:
    gatekeeper = ScriptedGatekeeper()
    result = _run(make_target(tmp_path), gatekeeper, fail_then_pass(tmp_path / "n", 1), max_iterations=3)

    assert result.termination_reason == "verified"
    assert result.iterations == 2
    assert gatekeeper.calls("fix") == 2


def test_success_on_last_permitted_attempt_is_verified(tmp_path: Path) -> None:
    result = _run(make_target(tmp_path), ScriptedGatekeeper(), fail_then_pass(tmp_path / "n", 1), max_iterations=2)

    assert result.termination_reason == "verified"
    assert result.iterations == 2


def test_repeated_failure_ends_exhausted(tmp_path: Path) -> None:
    result = _run(make_target(tmp_path), ScriptedGatekeeper(), python_check("raise SystemExit(1)"), max_iterations=2)

    assert result.termination_reason == "exhausted"
    assert result.verification_status == "rejected"
    assert result.iterations == 2
    assert result.fix_applied is True  # the patch stays recorded although it did not verify


def test_timeout_ends_without_another_retry(tmp_path: Path) -> None:
    gatekeeper = ScriptedGatekeeper()
    command = python_check("import time; print('started', flush=True); time.sleep(30)")
    result = _run(make_target(tmp_path), gatekeeper, command, max_iterations=3, verification_timeout_seconds=0.5)

    assert result.termination_reason == "timeout"
    assert result.verification_status == "unverified"
    assert result.iterations == 1
    assert gatekeeper.calls("fix") == 1
    assert result.test_results["timed_out"] is True
    assert result.test_results["returncode"] is None
    assert "started" in result.test_results["stdout"]


def test_launch_failure_ends_as_error(tmp_path: Path) -> None:
    result = _run(make_target(tmp_path), ScriptedGatekeeper(), ["no-such-verify-binary-7f3a"], max_iterations=3)

    assert result.termination_reason == "error"
    assert result.iterations == 1
    assert result.test_results["error_kind"] == "launch_error"
    assert result.termination_detail


def test_inspect_denial_blocks_before_rootcause_fix_and_verify(tmp_path: Path) -> None:
    (tmp_path / "outside.py").write_text("SENTINEL_SECRET = 1\n", encoding="utf-8")
    gatekeeper = ScriptedGatekeeper(analysis="see ../outside.py:1-1")
    result = _run(make_target(tmp_path), gatekeeper, CHECK_FIXED)

    assert result.termination_reason == "blocked"
    assert result.verification_status == "blocked"
    assert result.test_results == {}
    assert result.iterations == 0
    assert gatekeeper.calls("inspect") == gatekeeper.calls("rootcause") == gatekeeper.calls("fix") == 0
    assert not any("SENTINEL_SECRET" in prompt for prompt in gatekeeper.prompts)
    assert "../outside.py" in result.termination_detail


def test_fix_denial_blocks_verify_and_leaves_outside_file(tmp_path: Path) -> None:
    outside = tmp_path / "outside.py"
    outside.write_text("    return 1\n", encoding="utf-8")
    patch = "FILE:\n../outside.py\nFIND:\n    return 1\nREPLACE:\n    return 2"
    result = _run(make_target(tmp_path), ScriptedGatekeeper(fix=patch), CHECK_FIXED)

    assert result.termination_reason == "blocked"
    assert result.fix_applied is False and result.fix_diff == ""
    assert result.test_results == {}
    assert outside.read_text(encoding="utf-8") == "    return 1\n"


def test_passing_check_without_patch_is_not_called_a_repair(tmp_path: Path) -> None:
    result = _run(make_target(tmp_path), ScriptedGatekeeper(fix="No change needed."), python_check("pass"))

    assert result.termination_reason == "verified"
    assert result.fix_applied is False
    assert result.fix_diff == ""
