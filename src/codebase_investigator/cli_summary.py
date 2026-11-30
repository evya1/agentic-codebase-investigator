"""Plain-text summaries for CLI output (presentation only, no business logic)."""

from __future__ import annotations

import textwrap
from pathlib import Path

from codebase_investigator.shared.types_results import InvestigationResult

_WIDTH = 72
_INDENT = "  "


def _wrap(text: str) -> list[str]:
    """Wrap free text to the summary width with a two-space indent."""
    return textwrap.wrap(" ".join(text.split()), _WIDTH, initial_indent=_INDENT,
                         subsequent_indent=_INDENT) or [_INDENT + "(none)"]


def _diff_body(diff: str) -> list[str]:
    """Return only the changed lines of a unified diff, indented."""
    lines = [
        line for line in diff.splitlines()
        if line[:1] in "+-" and not line.startswith(("+++", "---"))
    ]
    return [_INDENT + line for line in lines] or [_INDENT + "(no diff)"]


def _command_lines(command: object) -> list[str]:
    """Render a verification command for reading (double-quoted, wrapped)."""
    parts = command if isinstance(command, list) else [str(command)]
    text = " ".join(f'"{part}"' if " " in str(part) else str(part) for part in parts)
    return textwrap.wrap(f"$ {text}", _WIDTH, initial_indent=_INDENT,
                         subsequent_indent=_INDENT * 2)


def format_demo_summary(result: InvestigationResult, output_dir: Path) -> str:
    """Summarize an offline demo run: input, selection, diagnosis, patch, check."""
    run_dir = output_dir / "runs" / "phase7-investigation"
    tests = result.test_results
    status = "PASSED" if tests.get("passed") else "FAILED"
    suspects = ", ".join(
        f"{s.file_path}:{s.line_start}-{s.line_end}" for s in result.suspects
    ) or "(none parsed)"
    lines = [
        "Offline demo: real LangGraph workflow, scripted model responses",
        "(no API key; the target is copied before any patch is applied)",
        "",
        "Bug report",
        *_wrap(result.original_problem),
        "",
        f"Target      andela/buggy-python @ {result.target_commit[:7]}",
        f"Work copy   {run_dir / 'target'}",
        f"Suspects    {suspects}",
        f"Files read  {result.files_read}",
        "",
        "Root cause",
        *_wrap(result.root_cause),
        "",
        f"Patch       {'applied to the work copy' if result.fix_applied else 'not applied'}",
        *_diff_body(result.fix_diff),
        "",
        "Verification",
        *_command_lines(tests.get("command", "")),
        f"{_INDENT}exit {tests.get('returncode')} -> {status}"
        f" (verify runs: {result.iterations})",
        "",
        f"Report      {output_dir / 'reports' / 'bug_analysis.md'}",
        f"Result      {run_dir / 'result.json'}",
    ]
    return "\n".join(lines)
