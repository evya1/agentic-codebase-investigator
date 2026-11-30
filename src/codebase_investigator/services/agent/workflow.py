"""Agent Workflow — assembles the LangGraph debugging state machine.

Linear nodes knowledge → analysis → suspect → inspect → rootcause → fix →
verify, with three conditional edges decided by ``outcome.py``: inspect and
fix stop the run when they recorded a path-policy denial, and verify retries
from suspect only after an ordinary failed check while attempts remain. Every
ending passes through the ``finish`` node, which records the termination
reason; reaching END is not evidence of success.
"""

from __future__ import annotations

import logging
from collections.abc import Hashable
from functools import partial
from pathlib import Path
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from codebase_investigator.services.agent import outcome
from codebase_investigator.services.agent.deps import NodeDeps
from codebase_investigator.services.agent.limits import (
    DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
    validate_timeout_seconds,
)
from codebase_investigator.services.agent.nodes.analysis import build_analysis_node
from codebase_investigator.services.agent.nodes.finish import FinishNode
from codebase_investigator.services.agent.nodes.fix import build_fix_node
from codebase_investigator.services.agent.nodes.inspect import build_inspect_node
from codebase_investigator.services.agent.nodes.knowledge import KnowledgeLoadNode
from codebase_investigator.services.agent.nodes.rootcause import build_rootcause_node
from codebase_investigator.services.agent.nodes.suspect import SuspectRankingNode
from codebase_investigator.services.agent.nodes.verify import VerificationNode
from codebase_investigator.services.agent.state import AgentState
from codebase_investigator.shared.gatekeeper import GatekeeperInterface

logger = logging.getLogger(__name__)

# Fallback when the caller does not supply config.agent.max_iterations.
_DEFAULT_MAX_ITERATIONS = 5

NODE_SEQUENCE = ("knowledge", "analysis", "suspect", "inspect", "rootcause", "fix", "verify")
FINISH_NODE = "finish"
# Unconditional edges; inspect→rootcause, fix→verify and verify→… are conditional.
LINEAR_EDGES = (("knowledge", "analysis"), ("analysis", "suspect"), ("suspect", "inspect"), ("rootcause", "fix"))


def build_nodes(deps: NodeDeps) -> dict[str, Any]:  # dict[str, Any]: LangGraph's add_node overloads require _Node[T], not plain Callable
    """Build workflow nodes (work sequence, then ``finish``) from the dependency bundle."""
    return {
        "knowledge": KnowledgeLoadNode(
            context_limit=deps.context_limit,
            target_path=deps.target_path,
        ),
        "analysis": build_analysis_node(deps),
        "suspect": SuspectRankingNode(max_suspects=deps.max_suspects),
        "inspect": build_inspect_node(deps),
        "rootcause": build_rootcause_node(deps),
        "fix": build_fix_node(deps),
        "verify": VerificationNode(
            command=deps.test_command,
            cwd=deps.target_path,
            timeout_seconds=deps.verification_timeout_seconds,
        ),
        FINISH_NODE: FinishNode(deps.max_iterations),
    }


def add_edges(graph: StateGraph, max_iterations: int) -> None:
    """Register START, linear, policy-stop, retry and finish edges."""
    graph.add_edge(START, NODE_SEQUENCE[0])
    for source, target in LINEAR_EDGES:
        graph.add_edge(source, target)
    for node, next_node in (("inspect", "rootcause"), ("fix", "verify")):
        routes: dict[Hashable, str] = {outcome.ROUTE_CONTINUE: next_node, outcome.ROUTE_BLOCKED: FINISH_NODE}
        graph.add_conditional_edges(node, outcome.policy_route, routes)
    graph.add_conditional_edges(
        "verify",
        partial(outcome.verify_route, max_iterations=max_iterations),
        {outcome.ROUTE_RETRY: "suspect", outcome.ROUTE_END: FINISH_NODE},
    )
    graph.add_edge(FINISH_NODE, END)


class WorkflowBuilder:
    """Assembles the workflow, its bounded verify retry loop and the finish node."""

    def __init__(
        self,
        target_path: Path | str = ".",
        max_iterations: int = _DEFAULT_MAX_ITERATIONS,
        max_suspects: int = 5,
        context_limit: int = 8000,
        gatekeeper: GatekeeperInterface | None = None,
        provider: str = "openai",
        test_command: list[str] | None = None,
        verification_timeout_seconds: float = DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
    ) -> None:
        """Initialize the builder.

        Args:
            max_iterations: Maximum verify runs. The agent service passes
                ``config['agent']['max_iterations']``.
            verification_timeout_seconds: Limit for each verify run, validated
                here so an invalid value fails before the workflow starts.
        """
        self.target_path = Path(target_path)
        self.max_iterations = max_iterations
        self.max_suspects = max_suspects
        self.context_limit = context_limit
        self.gatekeeper = gatekeeper
        self.provider = provider
        self.test_command = test_command or ["uv", "run", "pytest", "-q"]
        self.verification_timeout_seconds = validate_timeout_seconds(verification_timeout_seconds)
        self.deps = NodeDeps(
            gatekeeper=gatekeeper,
            provider=provider,
            target_path=self.target_path,
            context_limit=context_limit,
            max_suspects=max_suspects,
            test_command=self.test_command,
            verification_timeout_seconds=self.verification_timeout_seconds,
            max_iterations=max_iterations,
        )

    def build(self) -> CompiledStateGraph:
        """Build and compile the LangGraph debugging workflow."""
        graph = StateGraph(AgentState)

        for name, node in build_nodes(self.deps).items():
            graph.add_node(name, node)
        add_edges(graph, self.max_iterations)

        compiled = graph.compile()
        logger.info(
            "Compiled debugging workflow with %d nodes (max_iterations=%d, verify timeout=%gs)",
            len(NODE_SEQUENCE) + 1, self.max_iterations, self.verification_timeout_seconds,
        )
        return compiled

    def _verify_route(self, state: AgentState) -> str:
        """Route after verify; delegates to the canonical ``outcome.verify_route``."""
        return outcome.verify_route(state, self.max_iterations)
