"""Path-policy tests for ``CodeInspectionNode``: denied suspects are never read."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from codebase_investigator.services.agent.nodes.common import parse_suspects
from codebase_investigator.services.agent.nodes.inspect import CodeInspectionNode
from codebase_investigator.shared.types_results import ProviderResponse, Suspect

SENTINEL = "OUTSIDE-SENTINEL-INSPECT-9b2e"


class RecordingGatekeeper:
    """Fake gatekeeper that records every prompt it receives."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def send(self, provider: str, messages: list[dict[str, str]]) -> ProviderResponse:
        """Record the prompt and return a fixed analysis."""
        self.prompts.extend(message["content"] for message in messages)
        return ProviderResponse(text="looks off", input_tokens=2, output_tokens=1, provider=provider)


def _symlink(link: Path, target: Path | str, directory: bool = False) -> None:
    """Create a symlink or skip the test where the platform refuses."""
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unsupported here: {exc}")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Target root with a nested module next to an outside sentinel file."""
    root = tmp_path / "project"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "mod.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "outside_secret.py").write_text(f"SECRET = '{SENTINEL}'\n", encoding="utf-8")
    return root


def _run(project: Path, file_path: str) -> tuple[dict, RecordingGatekeeper]:
    """Inspect one suspect with a recording gatekeeper and prior counters."""
    gatekeeper = RecordingGatekeeper()
    node = CodeInspectionNode(project, gatekeeper, "fake")
    state = {"suspects": [Suspect(file_path, 1, 2, 1.0)], "inspected_code": "prior", "files_read": 3}
    return dict(node(state)), gatekeeper


def test_valid_nested_suspect_is_read_and_analysed(project: Path) -> None:
    result, gatekeeper = _run(project, "pkg/mod.py")
    assert result["inspected_code"].startswith("--- pkg/mod.py (lines 1-2) ---\n1: def f():\n2:     return 1")
    assert result["files_read"] == 4
    assert "policy_violation" not in result
    assert len(gatekeeper.prompts) == 1


@pytest.mark.parametrize(
    ("make", "reason"),
    [
        (lambda p: "../outside_secret.py", "traversal"),
        (lambda p: str(p.parent / "outside_secret.py"), "absolute"),
        (lambda p: str(p / "pkg" / "mod.py"), "absolute"),
    ],
    ids=["parent", "absolute-outside", "absolute-inside"],
)
def test_denied_suspect_stops_before_any_read(project: Path, make, reason: str) -> None:
    requested = make(project)
    result, gatekeeper = _run(project, requested)
    violation = result["policy_violation"]
    assert (violation["node"], violation["path"], violation["reason"]) == ("inspect", requested, reason)
    assert gatekeeper.prompts == []
    assert result["inspected_code"] == "prior"
    assert result["files_read"] == 3


@pytest.mark.parametrize(
    ("name", "reason"), [("leak.py", "outside_root"), ("linkdir/outside_secret.py", "outside_root"),
                         ("loop.py", "unresolvable")],
)
def test_symlink_escapes_and_loops_are_denied(project: Path, name: str, reason: str) -> None:
    _symlink(project / "leak.py", project.parent / "outside_secret.py")
    _symlink(project / "linkdir", project.parent, directory=True)
    _symlink(project / "loop.py", "loop.py")
    result, gatekeeper = _run(project, name)
    assert result["policy_violation"]["reason"] == reason
    assert gatekeeper.prompts == []
    assert SENTINEL not in repr(result)


def test_one_denied_suspect_blocks_every_read(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> str:
        raise AssertionError("no file may be read once a suspect is denied")

    monkeypatch.setattr(Path, "read_text", refuse)
    gatekeeper = RecordingGatekeeper()
    suspects = [Suspect("pkg/mod.py", 1, 2, 1.0), Suspect("../outside_secret.py", 1, 1, 1.0),
                Suspect("/elsewhere.py", 1, 1, 1.0)]
    result = CodeInspectionNode(project, gatekeeper)({"suspects": suspects})
    assert result["policy_violation"]["path"] == "../outside_secret.py"
    assert gatekeeper.prompts == []
    assert "inspected_code" not in result


def test_model_text_with_absolute_location_is_denied(project: Path) -> None:
    suspects = parse_suspects(f"the bug is in {project.parent / 'outside_secret.py'}:1-1")
    gatekeeper = RecordingGatekeeper()
    result = CodeInspectionNode(project, gatekeeper)({"suspects": suspects})
    assert result["policy_violation"]["reason"] == "absolute"
    assert gatekeeper.prompts == []


def test_in_root_symlink_reads_canonical_target(project: Path) -> None:
    _symlink(project / "alias.py", Path("pkg") / "mod.py")
    result, _ = _run(project, "alias.py")
    assert result["inspected_code"].startswith("--- alias.py (lines 1-2) ---\n1: def f():")


@pytest.mark.parametrize("name", ["pkg/missing.py", "pkg", "broken.py", "~/mod.py"])
def test_unreadable_in_root_paths_are_skipped_without_violation(project: Path, name: str) -> None:
    _symlink(project / "broken.py", "gone.py")
    result, gatekeeper = _run(project, name)
    assert "policy_violation" not in result
    assert result["inspected_code"] == "prior"
    assert result["files_read"] == 3
    assert gatekeeper.prompts == []
