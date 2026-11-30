"""Termination outcome consistency across SDK wiring, JSON, CLI and the report."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from codebase_investigator import __main__ as cli
from codebase_investigator.sdk import InvestigatorSDK
from codebase_investigator.sdk._wiring import build_services
from codebase_investigator.services.agent.limits import DEFAULT_VERIFICATION_TIMEOUT_SECONDS
from codebase_investigator.services.agent.service import AgentService
from codebase_investigator.services.agent.workflow import build_nodes
from codebase_investigator.services.analysis.bug_report import BugReporter
from codebase_investigator.shared.types_results import InvestigationResult, PipelineResult
from tests.mocks.scripted_gatekeeper import ScriptedGatekeeper, make_target, python_check


def _config(**agent: Any) -> dict[str, Any]:
    return {"provider": {"name": "openai"}, "agent": {"max_iterations": 2, **agent}}


def _agent(config: dict[str, Any]) -> AgentService:
    agent = build_services(config)[2]
    assert isinstance(agent, AgentService)
    return agent


def test_configured_timeout_reaches_the_verify_node() -> None:
    deps = _agent(_config(verification_timeout_seconds=0.75))._builder.deps
    assert deps.verification_timeout_seconds == 0.75
    assert build_nodes(deps)["verify"].timeout_seconds == 0.75


def test_legacy_config_without_key_gets_finite_default() -> None:
    deps = _agent(_config())._builder.deps
    assert build_nodes(deps)["verify"].timeout_seconds == DEFAULT_VERIFICATION_TIMEOUT_SECONDS


@pytest.mark.parametrize("value", [None, 0, -5, "300", True, float("inf")])
def test_invalid_configured_timeout_fails_clearly(value: object) -> None:
    with pytest.raises(ValueError, match="agent.verification_timeout_seconds"):
        build_services(_config(verification_timeout_seconds=value))


def test_invalid_timeout_in_config_file_makes_cli_fail(tmp_path: Path) -> None:
    config = json.loads(Path("config/setup.json").read_text(encoding="utf-8"))
    config["agent"]["verification_timeout_seconds"] = 0
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    assert cli.main(["--config", str(path), "investigate", "bug"]) == 1


def test_demo_receives_configured_timeout(tmp_path: Path) -> None:
    sdk = InvestigatorSDK(*([MagicMock()] * 5), config=_config(verification_timeout_seconds=12))
    with patch("codebase_investigator.phase7.run_phase7_investigation") as runner:
        sdk.run_offline_demo(tmp_path)
    assert runner.call_args.kwargs["verification_timeout_seconds"] == 12.0


def test_timeout_outcome_is_consistent_everywhere(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    service = AgentService(make_target(tmp_path), gatekeeper=ScriptedGatekeeper(), provider="scripted",
                           test_command=python_check("import time; time.sleep(30)"),
                           verification_timeout_seconds=0.5)
    result = service.investigate("value() should return 2")

    assert result.termination_reason == "timeout"
    assert service.get_state()["termination_reason"] == "timeout"
    assert json.loads(json.dumps(asdict(result), default=str))["termination_reason"] == "timeout"
    report = BugReporter.generate(result)
    assert "**Termination reason**: `timeout`" in report
    assert "exceeded its time limit" in report
    assert _cli_exit("investigate", result, caplog) == cli.EXIT_NOT_VERIFIED
    assert "timeout: Verification exceeded its time limit" in caplog.text


def _cli_exit(command: str, result: object, caplog: pytest.LogCaptureFixture, *extra: str) -> int:
    sdk = MagicMock()
    sdk.investigate_bug.return_value = sdk.full_pipeline.return_value = result
    sdk.run_naive_investigation.return_value = sdk.run_offline_demo.return_value = result
    with caplog.at_level(logging.WARNING), patch.object(cli.InvestigatorSDK, "from_config", return_value=sdk):
        return cli.main([command, *extra, "bug"]) if command != "demo" else cli.main(["demo", *extra])


@pytest.mark.parametrize("reason", ["exhausted", "timeout", "blocked", "error", "not_run"])
def test_workflow_commands_exit_non_zero_unless_verified(reason: str, caplog: pytest.LogCaptureFixture,
                                                         tmp_path: Path) -> None:
    result = InvestigationResult(termination_reason=reason)
    assert _cli_exit("investigate", result, caplog) == cli.EXIT_NOT_VERIFIED
    assert _cli_exit("pipeline", PipelineResult(investigation=result), caplog, "/target") == cli.EXIT_NOT_VERIFIED
    assert _cli_exit("demo", result, caplog, "--output-dir", str(tmp_path)) == cli.EXIT_NOT_VERIFIED


def test_verified_workflow_commands_exit_zero(caplog: pytest.LogCaptureFixture, tmp_path: Path) -> None:
    result = InvestigationResult(termination_reason="verified", test_results={"passed": True})
    assert _cli_exit("investigate", result, caplog) == 0
    assert _cli_exit("pipeline", PipelineResult(investigation=result), caplog, "/target") == 0
    assert _cli_exit("demo", result, caplog, "--output-dir", str(tmp_path)) == 0


def test_comparison_command_semantics_unchanged(caplog: pytest.LogCaptureFixture) -> None:
    """investigate-naive returns a comparison InvestigationResult (never runs the workflow)."""
    assert _cli_exit("investigate-naive", InvestigationResult(), caplog) == 0


def test_legacy_result_json_without_reason_is_not_success() -> None:
    legacy = json.loads(Path("artifacts/runs/phase7-investigation/result.json").read_text(encoding="utf-8"))
    assert "termination_reason" not in legacy  # historical evidence is left untouched
    fields = set(InvestigationResult.__dataclass_fields__)
    scalars = {k: v for k, v in legacy.items() if k in fields and k not in {"suspects", "token_usage", "evidence"}}
    result = InvestigationResult(**scalars)
    assert result.termination_reason == "not_run"
    assert "**Termination reason**: `not_run`" in BugReporter.generate(result)
