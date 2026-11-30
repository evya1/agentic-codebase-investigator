"""Path-policy tests for ``FixGenerationNode``: confined, existing-file-only patches."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from codebase_investigator.services.agent.nodes.fix import FixGenerationNode
from codebase_investigator.shared.types_results import ProviderResponse

SENTINEL = "OUTSIDE-SENTINEL-FIX-5d10"
MODULE = "def f():\n    return 1\n"
EXPECTED_DIFF = (
    "--- pkg/mod.py:before\n+++ pkg/mod.py:after\n@@ -1,2 +1,2 @@\n def f():\n-    return 1\n+    return 2\n"
)


class ScriptedGatekeeper:
    """Fake gatekeeper returning a fixed FILE/FIND/REPLACE response."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.prompts: list[str] = []

    def send(self, provider: str, messages: list[dict[str, str]]) -> ProviderResponse:
        """Record the prompt and return the scripted fix."""
        self.prompts.extend(message["content"] for message in messages)
        return ProviderResponse(text=self.text, input_tokens=1, output_tokens=1, provider=provider)


def _symlink(link: Path, target: Path | str, directory: bool = False) -> None:
    """Create a symlink or skip the test where the platform refuses."""
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unsupported here: {exc}")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Target root with a nested module, an outside sentinel and a sibling dir."""
    root = tmp_path / "project"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "mod.py").write_text(MODULE, encoding="utf-8")
    (tmp_path / "outside_secret.py").write_text(f"SECRET = '{SENTINEL}'\n", encoding="utf-8")
    (tmp_path / "project-backup").mkdir()
    (tmp_path / "project-backup" / "outside_secret.py").write_text(f"SECRET = '{SENTINEL}'\n", encoding="utf-8")
    return root


def _fix(project: Path, file_value: str, find: str = "return 1", replace: str = "return 2", **state) -> dict:
    """Run the fix node with a scripted FILE/FIND/REPLACE response."""
    text = f"FILE:\n{file_value}\nFIND:\n{find}\nREPLACE:\n{replace}"
    return dict(FixGenerationNode(project, ScriptedGatekeeper(text), "fake")(state))


def test_valid_patch_has_exact_relative_diff(project: Path) -> None:
    result = _fix(project, "  pkg/mod.py  ")
    assert result["fix_applied"] is True
    assert result["fix_diff"] == EXPECTED_DIFF
    assert (project / "pkg" / "mod.py").read_text(encoding="utf-8") == "def f():\n    return 2\n"
    assert "policy_violation" not in result


@pytest.mark.parametrize(
    ("make", "reason"),
    [
        (lambda p: "../outside_secret.py", "traversal"),
        (lambda p: str(p.parent / "outside_secret.py"), "absolute"),
        (lambda p: str(p / "pkg" / "mod.py"), "absolute"),
        (lambda p: "leak.py", "outside_root"),
        (lambda p: "linkdir/outside_secret.py", "outside_root"),
        (lambda p: "backup_link/outside_secret.py", "outside_root"),
        (lambda p: "loop.py", "unresolvable"),
    ],
    ids=["parent", "absolute-outside", "absolute-inside", "file-symlink", "dir-symlink", "sibling", "loop"],
)
def test_denied_write_changes_nothing(project: Path, make, reason: str) -> None:
    _symlink(project / "leak.py", project.parent / "outside_secret.py")
    _symlink(project / "linkdir", project.parent, directory=True)
    _symlink(project / "backup_link", project.parent / "project-backup", directory=True)
    _symlink(project / "loop.py", "loop.py")
    outside = [project.parent / "outside_secret.py", project.parent / "project-backup" / "outside_secret.py"]
    before = [path.read_bytes() for path in outside]
    result = _fix(project, make(project), find="SECRET", replace="PWNED")
    assert [path.read_bytes() for path in outside] == before
    assert (project / "pkg" / "mod.py").read_text(encoding="utf-8") == MODULE
    assert result["fix_applied"] is False
    assert result["fix_diff"] == ""
    assert result["policy_violation"]["node"] == "fix"
    assert result["policy_violation"]["reason"] == reason
    assert result["proposed_fix"].startswith("FILE:")
    assert SENTINEL not in repr(result)


@pytest.mark.parametrize("name", ["pkg/missing.py", "pkg", "broken.py", "~/mod.py", "$HOME/mod.py"])
def test_unpatchable_in_root_paths_create_nothing(project: Path, name: str, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(project / "pkg"))
    _symlink(project / "broken.py", "gone.py")
    result = _fix(project, name)
    assert result["fix_applied"] is False
    assert "policy_violation" not in result
    assert not (project / "gone.py").exists()
    assert not (project / "pkg" / "missing.py").exists()
    assert not (project / "~").exists()
    assert (project / "pkg" / "mod.py").read_text(encoding="utf-8") == MODULE


def test_find_text_absent_is_not_applied(project: Path) -> None:
    result = _fix(project, "pkg/mod.py", find="return 42")
    assert result["fix_applied"] is False
    assert result["fix_diff"] == ""


def test_in_root_symlink_patches_canonical_target(project: Path) -> None:
    _symlink(project / "alias.py", Path("pkg") / "mod.py")
    result = _fix(project, "alias.py")
    assert result["fix_diff"] == EXPECTED_DIFF
    assert (project / "alias.py").is_symlink()
    assert (project / "pkg" / "mod.py").read_text(encoding="utf-8") == "def f():\n    return 2\n"


def test_first_occurrence_and_unicode_are_preserved(project: Path) -> None:
    (project / "pkg" / "text.py").write_text("A = 'café'\nB = 'café'\n", encoding="utf-8")
    result = _fix(project, "pkg/text.py", find="café", replace="naïve ✓")
    assert result["fix_applied"] is True
    assert (project / "pkg" / "text.py").read_text(encoding="utf-8") == "A = 'naïve ✓'\nB = 'café'\n"


def test_later_denied_attempt_keeps_earlier_patch_evidence(project: Path) -> None:
    first = _fix(project, "pkg/mod.py")
    second = _fix(project, "../outside_secret.py", find="SECRET", replace="PWNED", **first)
    assert second["fix_applied"] is True
    assert second["fix_diff"] == EXPECTED_DIFF
    assert second["policy_violation"]["reason"] == "traversal"
    third = _fix(project, "pkg/mod.py", find="return 42", **first)
    assert (third["fix_applied"], third["fix_diff"]) == (True, EXPECTED_DIFF)
    prose = FixGenerationNode(project, ScriptedGatekeeper("Rename the variable."), "fake")(first)
    assert (prose["fix_applied"], prose["fix_diff"]) == (True, EXPECTED_DIFF)


def test_later_applied_attempt_appends_its_diff(project: Path) -> None:
    first = _fix(project, "pkg/mod.py")
    second = _fix(project, "pkg/mod.py", find="def f", replace="def g", **{**first, "fix_diff": "prior"})
    assert second["fix_applied"] is True
    assert second["fix_diff"].startswith("prior\n--- pkg/mod.py:before\n")
    assert "+def g():" in second["fix_diff"]
