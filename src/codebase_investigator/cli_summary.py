"""Plain-text summaries and exit codes for CLI output (presentation only).

The termination reason is decided by the agent service; this module only
renders it. Commands that run the investigation workflow exit with
``EXIT_NOT_VERIFIED`` unless the run terminated as ``verified``.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from codebase_investigator.shared.types_outcome import TerminationReason, outcome_sentence, parse_reason
from codebase_investigator.shared.types_results import InvestigationResult, PipelineResult

_WIDTH = 72
_INDENT = "  "
# Exit status for a completed investigation whose termination reason is not
# "verified" (exhausted, timeout, blocked, error, not_run). 1-3 stay reserved
# for command failures (see __main__.py).
EXIT_NOT_VERIFIED = 4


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


def investigation_of(result: object) -> InvestigationResult | None:
    """Return the investigation carried by a command result, if any."""
    if isinstance(result, PipelineResult):
        return result.investigation
    return result if isinstance(result, InvestigationResult) else None


def exit_code_for(result: object) -> int:
    """Return 0 for verified (or non-investigation) results, else ``EXIT_NOT_VERIFIED``."""
    investigation = investigation_of(result)
    if investigation is None:
        return 0
    verified = parse_reason(investigation.termination_reason) is TerminationReason.VERIFIED
    return 0 if verified else EXIT_NOT_VERIFIED


def outcome_line(result: InvestigationResult) -> str:
    """One-line outcome: the reason followed by the plain-language sentence."""
    sentence = outcome_sentence(result.termination_reason, result.fix_applied, result.termination_detail)
    return f"{parse_reason(result.termination_reason).value}: {sentence}"


def _check_line(tests: dict[str, object], runs: int) -> str:
    """Render the last verification record without implying success."""
    if tests.get("timed_out") is True:
        status = f"timed out after {tests.get('timeout_seconds')} s; process group stopped"
    elif tests.get("error_kind"):
        status = f"could not run: {tests.get('error_message', '')}"
    elif "returncode" in tests:
        status = f"exit {tests.get('returncode')} -> {'PASSED' if tests.get('passed') is True else 'FAILED'}"
    else:
        status = "no verification record"
    return f"{_INDENT}{status} (verify runs: {runs})"


def format_demo_summary(result: InvestigationResult, output_dir: Path) -> str:
    """Summarize an offline demo run: input, selection, diagnosis, patch, check."""
    run_dir = output_dir / "runs" / "phase7-investigation"
    tests = result.test_results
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
        _check_line(tests, result.iterations),
        "",
        "Outcome",
        *_wrap(outcome_line(result)),
        "",
        f"Report      {output_dir / 'reports' / 'bug_analysis.md'}",
        f"Result      {run_dir / 'result.json'}",
    ]
    return "\n".join(lines)
