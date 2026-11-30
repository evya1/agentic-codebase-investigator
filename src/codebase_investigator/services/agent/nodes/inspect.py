"""Code Inspection Node — fetches and analyzes relevant code snippets.

Suspect paths come from model text, so every one is checked with
``path_policy.confine`` before any file is read. One denied path stops the
node: nothing is read, no provider call is made, and ``policy_violation`` is
set for the workflow to end the run.
"""

from __future__ import annotations

import logging
from pathlib import Path

from codebase_investigator.services.agent.deps import NodeDeps
from codebase_investigator.services.agent.nodes import common
from codebase_investigator.services.agent.path_policy import PathPolicyError, confine
from codebase_investigator.services.agent.state import AgentState
from codebase_investigator.shared.gatekeeper import GatekeeperInterface
from codebase_investigator.shared.types_results import Suspect

logger = logging.getLogger(__name__)

_INSPECTION_PROMPT = (
    "You are a code reviewer. The following code snippets are suspected to contain a bug.\n"
    "Highlight any suspicious patterns, off-by-one errors, null dereferences, "
    "incorrect logic, or resource leaks you observe. Be concise.\n\n"
    "Code snippets:\n{snippets}"
)


class CodeInspectionNode:
    """Fetches code snippets for ranked suspects and performs LLM analysis."""

    def __init__(
        self,
        target_path: Path,
        gatekeeper: GatekeeperInterface | None = None,
        provider: str = "openai",
    ) -> None:
        """Initialize with the target codebase root and optional gatekeeper.

        Args:
            target_path: Root directory of the codebase being investigated.
            gatekeeper: Optional gatekeeper used for LLM inspection calls.
            provider: LLM provider name passed to the gatekeeper.
        """
        self.target_path = target_path
        self.deps = NodeDeps(
            gatekeeper=gatekeeper,
            provider=provider,
            target_path=Path(target_path),
        )

    def __call__(self, state: AgentState) -> AgentState:
        """Inspect code for all ranked suspects.

        Returns:
            State with ``inspected_code`` and ``files_read`` updated, or, when a
            suspect path is denied, the unchanged state plus ``policy_violation``.
        """
        suspects = state.get("suspects", [])
        if not suspects:
            logger.info("CodeInspectionNode: no suspects to inspect")
            return state

        try:
            located = [(suspect, confine(self.target_path, suspect.file_path)) for suspect in suspects]
        except PathPolicyError as denial:
            logger.warning("CodeInspectionNode: denied path %r (%s)", denial.requested, denial.reason)
            return {**state, "policy_violation": denial.violation("inspect")}

        snippets: list[str] = []
        for suspect, file_path in located:
            snippet = self._read_snippet(suspect, file_path)
            if snippet:
                snippets.append(snippet)

        if not snippets:
            logger.info("CodeInspectionNode: no valid snippets extracted")
            return state

        raw_code = "\n".join(snippets)
        prompt = _INSPECTION_PROMPT.format(snippets=raw_code)
        response = common.call_llm(self.deps, state, "inspect", prompt)
        analysis = response.text.strip()

        inspected = raw_code
        if analysis:
            inspected = f"{raw_code}\n\n## Inspection Analysis\n{analysis}"

        previous_reads = state.get("files_read", 0)
        return {
            **common.state_with_tokens(state, response),
            "inspected_code": inspected,
            "files_read": previous_reads + len(snippets),
        }

    def _read_snippet(self, suspect: Suspect, file_path: Path) -> str | None:
        """Read a code snippet for a single suspect.

        Args:
            suspect: The suspect location; its ``file_path`` labels the snippet.
            file_path: Canonical path already approved by ``confine``.
        """
        if not file_path.is_file():
            logger.warning("CodeInspectionNode: file not found: %s", suspect.file_path)
            return None

        if suspect.line_start < 1:
            logger.warning(
                "CodeInspectionNode: invalid line_start=%d in %s (1-based)",
                suspect.line_start,
                suspect.file_path,
            )
            return None

        lines = file_path.read_text(encoding="utf-8").splitlines()
        start = suspect.line_start
        end = min(suspect.line_end, len(lines))

        if start > end:
            logger.warning(
                "CodeInspectionNode: invalid range %d-%d in %s",
                suspect.line_start,
                suspect.line_end,
                suspect.file_path,
            )
            return None

        header = f"--- {suspect.file_path} (lines {start}-{end}) ---"
        body = "\n".join(
            f"{ln}: {line}" for ln, line in enumerate(lines[start - 1 : end], start)
        )
        logger.info(
            "CodeInspectionNode: read %d lines from %s",
            end - start + 1,
            suspect.file_path,
        )
        return f"{header}\n{body}"


def build_inspect_node(deps: NodeDeps) -> CodeInspectionNode:
    """Build the inspection node from workflow dependencies."""
    return CodeInspectionNode(deps.target_path, deps.gatekeeper, deps.provider)
