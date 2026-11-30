"""Unit tests for ``path_policy.confine``, ``is_within`` and ``PathPolicyError``."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from codebase_investigator.services.agent.path_policy import (
    PathPolicyError,
    canonical_root,
    confine,
    is_within,
)

SENTINEL = "OUTSIDE-SENTINEL-CONFINE-41c7"


def _symlink(link: Path, target: Path | str, directory: bool = False) -> None:
    """Create a symlink or skip the test where the platform refuses."""
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unsupported here: {exc}")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Target root with one nested module, an outside sentinel and a sibling."""
    root = tmp_path / "project"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "mod.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "outside_secret.py").write_text(f"SECRET = '{SENTINEL}'\n", encoding="utf-8")
    (tmp_path / "project-backup").mkdir()
    (tmp_path / "project-backup" / "mod.py").write_text(f"X = '{SENTINEL}'\n", encoding="utf-8")
    return root


def _reason(root: Path, requested: str) -> str:
    """Return the denial reason for ``requested`` (fails if it is accepted)."""
    with pytest.raises(PathPolicyError) as caught:
        confine(root, requested)
    return caught.value.reason


def test_nested_relative_path_is_canonical(project: Path) -> None:
    assert confine(project, "pkg/mod.py") == (project / "pkg" / "mod.py").resolve()
    assert confine(project, "  ./pkg//mod.py \n") == (project / "pkg" / "mod.py").resolve()


@pytest.mark.parametrize("requested", ["", "   ", "\n\t"])
def test_empty_paths_are_denied(project: Path, requested: str) -> None:
    assert _reason(project, requested) == "empty"


def test_absolute_paths_are_denied_even_inside_root(project: Path) -> None:
    assert _reason(project, str(project.parent / "outside_secret.py")) == "absolute"
    assert _reason(project, str(project / "pkg" / "mod.py")) == "absolute"


@pytest.mark.parametrize(
    "requested",
    ["../outside_secret.py", "pkg/../../outside_secret.py", "pkg/../mod.py", "../project-backup/mod.py"],
)
def test_parent_components_are_denied_before_resolving(project: Path, requested: str) -> None:
    assert _reason(project, requested) == "traversal"


def test_sibling_with_shared_prefix_is_outside(project: Path) -> None:
    sibling = project.parent / "project-backup"
    assert not is_within(project, sibling / "mod.py")
    _symlink(project / "backup_link", sibling, directory=True)
    assert _reason(project, "backup_link/mod.py") == "outside_root"


def test_escaping_file_and_directory_symlinks_are_denied(project: Path) -> None:
    _symlink(project / "leak.py", project.parent / "outside_secret.py")
    _symlink(project / "linkdir", project.parent, directory=True)
    assert _reason(project, "leak.py") == "outside_root"
    assert _reason(project, "linkdir/outside_secret.py") == "outside_root"
    assert not is_within(project, project / "linkdir" / "outside_secret.py")


def test_in_root_symlink_returns_its_canonical_target(project: Path) -> None:
    _symlink(project / "alias.py", Path("pkg") / "mod.py")
    assert confine(project, "alias.py") == (project / "pkg" / "mod.py").resolve()


def test_missing_and_broken_in_root_paths_are_returned_unchecked(project: Path) -> None:
    _symlink(project / "broken.py", "gone.py")
    assert confine(project, "pkg/missing.py") == project.resolve() / "pkg" / "missing.py"
    assert confine(project, "broken.py") == project.resolve() / "gone.py"
    assert confine(project, "pkg/mod.py/child.py") == project.resolve() / "pkg" / "mod.py" / "child.py"


def test_broken_symlink_pointing_outside_is_denied(project: Path) -> None:
    _symlink(project / "dangling.py", project.parent / "nowhere.py")
    assert _reason(project, "dangling.py") == "outside_root"


def test_symlink_loop_and_nul_byte_are_unresolvable(project: Path) -> None:
    _symlink(project / "loop.py", "loop.py")
    assert _reason(project, "loop.py") == "unresolvable"
    assert _reason(project, "pkg/a\x00b.py") == "unresolvable"
    assert not is_within(project, project / "loop.py")


def test_home_and_variables_are_not_expanded(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(project.parent))
    assert confine(project, "~/outside_secret.py") == project.resolve() / "~" / "outside_secret.py"
    assert confine(project, "$HOME/outside_secret.py") == project.resolve() / "$HOME" / "outside_secret.py"


def test_symlinked_root_is_canonicalized(project: Path) -> None:
    alias_root = project.parent / "root_alias"
    _symlink(alias_root, project, directory=True)
    assert canonical_root(alias_root) == project.resolve()
    assert confine(alias_root, "pkg/mod.py") == (project / "pkg" / "mod.py").resolve()


def test_error_records_request_and_builds_violation(project: Path) -> None:
    with pytest.raises(PathPolicyError) as caught:
        confine(project, " ../outside_secret.py")
    error = caught.value
    assert not isinstance(error, OSError | ValueError)
    assert error.requested == " ../outside_secret.py"
    assert error.root == project
    violation = error.violation("fix")
    assert violation["node"] == "fix"
    assert violation["path"] == " ../outside_secret.py"
    assert violation["reason"] == "traversal"
    assert "traversal" in violation["message"]
    assert SENTINEL not in violation["message"]
    assert str(project.parent) not in violation["message"]
