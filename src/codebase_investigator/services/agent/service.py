"""Agent service facade implementing the agent contract."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from codebase_investigator.services.agent.interface import AgentServiceInterface
from codebase_investigator.services.agent.limits import DEFAULT_VERIFICATION_TIMEOUT_SECONDS
from codebase_investigator.services.agent.outcome import resolve_termination
from codebase_investigator.services.agent.state import AgentState
from codebase_investigator.services.agent.workflow import WorkflowBuilder
from codebase_investigator.shared.gatekeeper import GatekeeperInterface
from codebase_investigator.shared.types import InvestigationResult
from codebase_investigator.shared.types_outcome import VERIFICATION_STATUS_BY_REASON, parse_reason


class AgentService(AgentServiceInterface):
    """Run the LangGraph investigation workflow and expose its state."""

    def __init__(
        self,
        target_path: Path,
        max_iterations: int = 5,
        max_suspects: int = 5,
        context_limit: int = 8000,
        gatekeeper: GatekeeperInterface | None = None,
        provider: str = "openai",
        test_command: list[str] | None = None,
        verification_timeout_seconds: float = DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
    ) -> None:
        """Initialize the workflow service.

        Args:
            test_command: Command the verify node runs inside ``target_path``.
                ``None`` keeps the workflow default (``uv run pytest -q``).
            verification_timeout_seconds: Limit for each verify run
                (``agent.verification_timeout_seconds``); validated on construction.
        """
        self._max_iterations = max_iterations
        self._target_path = target_path
        self._builder = WorkflowBuilder(
            target_path=target_path,
            max_iterations=max_iterations,
            max_suspects=max_suspects,
            context_limit=context_limit,
            gatekeeper=gatekeeper,
            provider=provider,
            test_command=test_command,
            verification_timeout_seconds=verification_timeout_seconds,
        )
        self._state: AgentState = {}

    def investigate(
        self,
        bug_report: str,
        graph_path: Path | None = None,
        vault_path: Path | None = None,
    ) -> InvestigationResult:
        """Run a bug investigation and return a structured result."""
        state: AgentState = {"bug_report": bug_report, "iterations": 0}
        state["target_path"] = str(self._target_path)
        state["mode"] = "graph" if graph_path or vault_path else "naive"
        if graph_path:
            state["graph_context"] = str(graph_path)
        if vault_path:
            state["vault_context"] = str(vault_path)
        if state["mode"] == "naive":
            state["source_context"] = str(self._target_path)

        self._state = self._invoke_workflow(state)
        result = InvestigationResult(
            root_cause=self._state.get("root_cause", ""),
            suspects=self._state.get("suspects", []),
            proposed_fix=self._state.get("proposed_fix", ""),
            fix_applied=self._state.get("fix_applied", False),
            test_results=self._state.get("test_results", {}),
            original_problem=self._state.get("bug_report", ""),
            fix_diff=self._state.get("fix_diff", ""),
            files_read=self._state.get("files_read", 0),
            iterations=self._state.get("iterations", 0),
        )
        self._apply_termination(result)
        if "token_usage" in self._state:
            result.token_usage = self._state["token_usage"]
        return result

    def _apply_termination(self, result: InvestigationResult) -> None:
        """Copy the termination reason into the result and derive the evidence status.

        The ``finish`` node normally stores the reason; if the state lacks one
        (for example a stubbed workflow), the same canonical resolver decides.
        """
        reason, detail = resolve_termination(self._state, self._max_iterations)
        if "termination_reason" in self._state:
            reason = parse_reason(self._state["termination_reason"])
            detail = self._state.get("termination_detail", "")
        result.termination_reason = reason.value
        result.termination_detail = detail
        result.verification_status = VERIFICATION_STATUS_BY_REASON[reason]

    def get_state(self) -> dict[str, Any]:
        """Return the latest workflow state."""
        return dict(self._state)

    def _invoke_workflow(self, state: AgentState) -> AgentState:
        """Invoke the compiled LangGraph workflow."""
        result = self._builder.build().invoke(state)
        return cast(AgentState, dict(result))
