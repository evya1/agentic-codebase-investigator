"""Knowledge Load Node — loads graph + vault context into agent state.

Populates the graph_context and vault_context fields in AgentState
by reading from the graph data and vault files.

Implementation: **Phase 4** (T4.09)
"""

from __future__ import annotations

import logging
from pathlib import Path

from codebase_investigator.services.agent.nodes.context_readers import read_path_context, read_source_context
from codebase_investigator.services.agent.state import AgentState

logger = logging.getLogger(__name__)


class KnowledgeLoadNode:
    """Loads graph and vault context into the agent state.

    Reads graph summary and vault notes, then updates the state
    with the combined context for downstream nodes.

    Attributes:
        None — stateless node.
    """

    def __init__(self, context_limit: int = 8000, target_path: Path | str = ".") -> None:
        """Initialize with a context character budget and the authorized target root.

        Args:
            context_limit: Maximum characters loaded per context field.
            target_path: Root that bounds naive-mode source reads.
        """
        self.context_limit = context_limit
        self.target_path = Path(target_path)

    def __call__(self, state: AgentState) -> AgentState:
        """Load context into state.

        Naive mode reads source only inside ``target_path``; graph mode reads
        the caller-selected graph file and vault directory (empty → no context).

        Args:
            state: Current agent state.

        Returns:
            State with graph_context and vault_context populated.
        """
        logger.info("KnowledgeLoadNode: loading context")
        if state.get("mode") == "naive":
            source_context = read_source_context(
                state.get("source_context", str(self.target_path)),
                self.context_limit,
                self.target_path,
            )
            return {**state, "source_context": source_context}

        graph_context = read_path_context(state.get("graph_context", ""), self.context_limit)
        vault_context = read_path_context(state.get("vault_context", ""), self.context_limit)
        return {**state, "graph_context": graph_context, "vault_context": vault_context}
