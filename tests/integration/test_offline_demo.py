"""Offline demo regression: the SDK entry point patches a copy, never the fixture."""

from __future__ import annotations

from pathlib import Path

from codebase_investigator.sdk import InvestigatorSDK

FIXTURE_FOOBAR = Path("graph-home/.graphify/repos/andela/buggy-python/snippets/foobar.py")


def test_offline_demo_patches_work_copy_and_verifies(tmp_path: Path) -> None:
    """The demo applies the fix to its work copy, passes the check, and records one verify run."""
    before = FIXTURE_FOOBAR.read_text(encoding="utf-8")

    result = InvestigatorSDK.from_config("config/setup.json").run_offline_demo(tmp_path)

    work_copy = tmp_path / "runs" / "phase7-investigation" / "target" / "snippets" / "foobar.py"
    assert result.fix_applied is True
    assert result.test_results["passed"] is True
    assert result.iterations == 1
    assert result.termination_reason == "verified"
    assert result.verification_status == "verified"
    assert result.test_results["timed_out"] is False
    assert "def foo(bar=None):" in work_copy.read_text(encoding="utf-8")
    assert FIXTURE_FOOBAR.read_text(encoding="utf-8") == before
    assert (tmp_path / "reports" / "bug_analysis.md").is_file()
