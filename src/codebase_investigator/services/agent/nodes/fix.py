"""Fix Generation Node — proposes and applies code fix.

Generates a fix based on the root cause analysis and applies it to an
existing file in the target. The ``FILE:`` value comes from model text, so it
goes through ``path_policy.confine`` first; a denied path is never read or
written and sets ``policy_violation`` instead. Nothing is ever created.

Patch state is cumulative across retries (see ``accumulate_patch``). Diff
headers use the repository-relative canonical path, never an absolute one.

Implementation: **Phase 4** (T4.14)
"""

from __future__ import annotations

import difflib
import logging
from pathlib import Path

from codebase_investigator.services.agent.deps import NodeDeps
from codebase_investigator.services.agent.nodes import common
from codebase_investigator.services.agent.path_policy import PathPolicyError, canonical_root, confine
from codebase_investigator.services.agent.state import AgentState
from codebase_investigator.shared.gatekeeper import GatekeeperInterface

logger = logging.getLogger(__name__)


class FixGenerationNode:
    """Generates and applies a code fix.

    Uses the gatekeeper to call the LLM with the root cause
    and produces a proposed fix, then applies it.

    Attributes:
        None — stateless node.
    """

    def __init__(
        self,
        target_path: Path | str = ".",
        gatekeeper: GatekeeperInterface | None = None,
        provider: str = "openai",
    ) -> None:
        """Initialize with target root and optional Gatekeeper dependency."""
        self.target_path = Path(target_path)
        self.deps = NodeDeps(
            gatekeeper=gatekeeper,
            provider=provider,
            target_path=self.target_path,
        )

    def __call__(self, state: AgentState) -> AgentState:
        """Generate and apply fix.

        Args:
            state: Current agent state.

        Returns:
            State with ``proposed_fix`` set, ``fix_applied``/``fix_diff``
            accumulated, and ``policy_violation`` set when the path was denied.
        """
        logger.info("FixGenerationNode: generating fix")
        prompt = (
            "Propose a fix. Optional apply format: FILE:, FIND:, REPLACE:.\n"
            f"Root cause:\n{state.get('root_cause', '')}\n\nCode:\n{state.get('inspected_code', '')}"
        )
        response = common.call_llm(self.deps, state, "fix", prompt)
        proposed = response.text.strip()
        updated: AgentState = {**common.state_with_tokens(state, response), "proposed_fix": proposed}
        try:
            applied, diff = self._apply_replacement(proposed)
        except PathPolicyError as denial:
            logger.warning("FixGenerationNode: denied path %r (%s)", denial.requested, denial.reason)
            updated["policy_violation"] = denial.violation("fix")
            applied, diff = False, ""
        updated["fix_applied"], updated["fix_diff"] = accumulate_patch(state, applied, diff)
        return updated

    def _apply_replacement(self, proposed: str) -> tuple[bool, str]:
        """Apply a simple FILE/FIND/REPLACE model response to an existing file.

        Returns:
            ``(applied, diff)``; ``(False, "")`` when the response has no
            apply sections, the file is missing or not a regular file, or
            FIND does not occur. Only the first occurrence is replaced.

        Raises:
            PathPolicyError: When the FILE path is denied; nothing was read.
        """
        sections = self._sections(proposed)
        if not {"FILE", "FIND", "REPLACE"} <= sections.keys():
            return False, ""
        file_path = confine(self.target_path, sections["FILE"])
        if not file_path.is_file():
            return False, ""
        original = file_path.read_text(encoding="utf-8")
        if sections["FIND"] not in original:
            return False, ""
        updated = original.replace(sections["FIND"], sections["REPLACE"], 1)
        file_path.write_text(updated, encoding="utf-8")
        display_path = file_path.relative_to(canonical_root(self.target_path)).as_posix()
        return True, self._diff(display_path, original, updated)

    @staticmethod
    def _diff(file_path: str, before: str, after: str) -> str:
        """Build a unified diff labelled ``<path>:before`` / ``<path>:after``."""
        return "".join(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"{file_path}:before",
                tofile=f"{file_path}:after",
            )
        )

    @staticmethod
    def _sections(text: str) -> dict[str, str]:
        """Parse FILE/FIND/REPLACE sections from text."""
        result: dict[str, str] = {}
        current = ""
        for line in text.splitlines():
            if line in {"FILE:", "FIND:", "REPLACE:"}:
                current = line[:-1]
                result[current] = ""
            elif current:
                result[current] = f"{result[current]}{line}\n"
        return {key: value.rstrip("\n") for key, value in result.items()}


def accumulate_patch(state: AgentState, applied_now: bool, new_diff: str) -> tuple[bool, str]:
    """Merge this attempt into the patch state carried across retries.

    Returns:
        ``(fix_applied, fix_diff)``: applied if any attempt applied; the prior
        diff followed by ``new_diff`` when this attempt applied, else unchanged.
    """
    prior_diff = state.get("fix_diff", "")
    if not applied_now:
        return bool(state.get("fix_applied", False)), prior_diff
    separator = "\n" if prior_diff and not prior_diff.endswith("\n") else ""
    return True, f"{prior_diff}{separator}{new_diff}"


def build_fix_node(deps: NodeDeps) -> FixGenerationNode:
    """Build the fix-generation node from workflow dependencies."""
    return FixGenerationNode(deps.target_path, deps.gatekeeper, deps.provider)
