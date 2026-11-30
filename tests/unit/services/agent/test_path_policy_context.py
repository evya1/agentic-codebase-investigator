"""Path-policy tests for the source, graph and vault context readers."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from codebase_investigator.services.agent.nodes.analysis import BugAnalysisNode
from codebase_investigator.services.agent.nodes.common import read_path_context, read_source_context
from codebase_investigator.services.agent.nodes.knowledge import KnowledgeLoadNode
from codebase_investigator.shared.types_results import ProviderResponse

SENTINEL = "OUTSIDE-SENTINEL-CONTEXT-e83a"


class RecordingGatekeeper:
    """Fake gatekeeper that records every prompt it receives."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def send(self, provider: str, messages: list[dict[str, str]]) -> ProviderResponse:
        """Record the prompt and return an empty analysis."""
        self.prompts.extend(message["content"] for message in messages)
        return ProviderResponse(text="", provider=provider)


def _symlink(link: Path, target: Path | str, directory: bool = False) -> None:
    """Create a symlink or skip the test where the platform refuses."""
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unsupported here: {exc}")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Target root plus outside sentinel source, notes, graph and vault."""
    root = tmp_path / "project"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "mod.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (root / ".venv").mkdir()
    (root / ".venv" / "hidden.py").write_text("HIDDEN = 1\n", encoding="utf-8")
    (tmp_path / "outside_secret.py").write_text(f"SECRET = '{SENTINEL}'\n", encoding="utf-8")
    (tmp_path / "outside_dir").mkdir()
    (tmp_path / "outside_dir" / "o.py").write_text(f"O = '{SENTINEL}'\n", encoding="utf-8")
    (tmp_path / "outside_dir" / "o.md").write_text(f"# {SENTINEL}\n", encoding="utf-8")
    (tmp_path / "graph.json").write_text('{"nodes": ["PaymentService"]}', encoding="utf-8")
    (tmp_path / "vault").mkdir()
    (tmp_path / "vault" / "index.md").write_text("# Index\nPaymentService\n", encoding="utf-8")
    return root


def test_source_scan_reads_nested_files_and_skips_hidden(project: Path) -> None:
    context = read_source_context(str(project), 1000, project)
    assert context == "--- pkg/mod.py ---\ndef f():\n    return 1\n"
    assert read_source_context(str(project), 10, project) == "--- pkg/mo"


def test_source_scan_excludes_file_and_directory_symlink_escapes(project: Path) -> None:
    _symlink(project / "leak.py", project.parent / "outside_secret.py")
    _symlink(project / "linkdir", project.parent / "outside_dir", directory=True)
    _symlink(project / "alias.py", Path("pkg") / "mod.py")
    context = read_source_context(str(project), 5000, project)
    assert SENTINEL not in context
    assert "--- alias.py ---" in context
    assert "--- pkg/mod.py ---" in context


def test_source_scan_skips_broken_links_and_directories(project: Path) -> None:
    _symlink(project / "dead.py", "gone.py")
    (project / "folder.py").mkdir()
    assert read_source_context(str(project), 1000, project) == "--- pkg/mod.py ---\ndef f():\n    return 1\n"


def test_source_paths_outside_root_are_not_read(project: Path) -> None:
    _symlink(project / "linkdir", project.parent / "outside_dir", directory=True)
    assert read_source_context(str(project.parent / "outside_secret.py"), 1000, project) == ""
    assert read_source_context(str(project.parent / "outside_dir"), 1000, project) == ""
    assert read_source_context(str(project / "linkdir"), 1000, project) == ""
    assert "def f" in read_source_context(str(project / "pkg" / "mod.py"), 1000, project)


def test_inline_text_is_returned_truncated(project: Path) -> None:
    assert read_source_context("not a path at all", 5, project) == "not a"
    assert read_source_context("x" * 400, 10, project) == "x" * 10
    assert read_path_context("inline graph summary", 6) == "inline"


def test_empty_context_does_not_scan_working_directory(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path / "outside_dir")
    for blank in ("", "   "):
        assert read_source_context(blank, 1000, project) == ""
        assert read_path_context(blank, 1000) == ""
    state = KnowledgeLoadNode(1000, project)({"mode": "graph", "graph_context": str(tmp_path / "graph.json")})
    assert state["vault_context"] == ""
    assert "PaymentService" in state["graph_context"]


def test_home_style_paths_are_not_expanded(project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "outside_dir"))
    monkeypatch.chdir(project)
    assert read_source_context("~", 1000, project) == "~"
    assert read_source_context("$HOME/o.py", 1000, project) == "$HOME/o.py"
    assert read_path_context("~/o.md", 1000) == "~/o.md"


def test_external_graph_and_vault_still_load(project: Path, tmp_path: Path) -> None:
    state = {"mode": "graph", "graph_context": str(tmp_path / "graph.json"), "vault_context": str(tmp_path / "vault")}
    result = KnowledgeLoadNode(1000, project)(state)
    assert "PaymentService" in result["graph_context"]
    assert result["vault_context"] == "--- index.md ---\n# Index\nPaymentService\n"


def test_vault_note_symlinks_escaping_the_vault_are_skipped(project: Path, tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    _symlink(vault / "leak.md", tmp_path / "outside_dir" / "o.md")
    _symlink(vault / "linked", tmp_path / "outside_dir", directory=True)
    _symlink(vault / "alias.md", "index.md")
    context = read_path_context(str(vault), 5000)
    assert SENTINEL not in context
    assert "--- alias.md ---" in context
    assert "--- index.md ---" in context


def test_naive_knowledge_keeps_outside_source_from_provider(project: Path) -> None:
    _symlink(project / "leak.py", project.parent / "outside_secret.py")
    _symlink(project / "linkdir", project.parent / "outside_dir", directory=True)
    gatekeeper = RecordingGatekeeper()
    state = KnowledgeLoadNode(5000, project)({"mode": "naive", "bug_report": "f returns 1"})
    BugAnalysisNode(gatekeeper, "fake")(state)
    assert "def f" in gatekeeper.prompts[0]
    assert SENTINEL not in gatekeeper.prompts[0]
    outside = KnowledgeLoadNode(5000, project)({"mode": "naive", "source_context": str(project.parent)})
    assert outside["source_context"] == ""
