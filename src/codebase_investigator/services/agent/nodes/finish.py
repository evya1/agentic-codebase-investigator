"""Finish Node — records why the workflow stopped.

Every route that ends the investigation (verified, exhausted, timeout,
blocked, error) passes through this node, which writes the termination
reason from the canonical resolver in ``services/agent/outcome.py`` into the
state. Reaching LangGraph's END is therefore never mistaken for success.
"""

from __future__ import annotations

import logging

from codebase_investigator.services.agent.outcome import resolve_termination
from codebase_investigator.services.agent.state import AgentState
from codebase_investigator.shared.types_outcome import TerminationReason

logger = logging.getLogger(__name__)


class FinishNode:
    """Terminal node that stores ``termination_reason`` and ``termination_detail``."""

    def __init__(self, max_iterations: int) -> None:
        """Initialize with the verify-attempt budget used to recognise exhaustion."""
        self.max_iterations = max_iterations

    def __call__(self, state: AgentState) -> AgentState:
        """Resolve the termination reason for the final state.

        Args:
            state: Final workflow state.

        Returns:
            State with ``termination_reason`` and ``termination_detail`` set.
        """
        reason, detail = resolve_termination(state, self.max_iterations)
        level = logging.INFO if reason is TerminationReason.VERIFIED else logging.WARNING
        logger.log(level, "Workflow finished: %s. %s", reason.value, detail)
        return {**state, "termination_reason": reason.value, "termination_detail": detail}
