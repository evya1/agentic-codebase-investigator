"""Shared helpers for agent LangGraph nodes.

The bounded context readers live in ``context_readers``; they are re-exported
here so existing ``nodes.common`` imports keep working.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from codebase_investigator.services.agent.nodes.context_readers import read_path_context, read_source_context
from codebase_investigator.shared.gatekeeper import GatekeeperInterface
from codebase_investigator.shared.types_metrics import TokenMetrics
from codebase_investigator.shared.types_results import ProviderResponse, Suspect

if TYPE_CHECKING:
    from codebase_investigator.services.agent.deps import NodeDeps
    from codebase_investigator.services.agent.state import AgentState

__all__ = [
    "assistant_message",
    "call_gatekeeper",
    "call_llm",
    "context_for_prompt",
    "merge_tokens",
    "parse_suspects",
    "read_path_context",
    "read_source_context",
    "state_with_tokens",
]

_SUSPECT_RE = re.compile(r"(?P<file>[\w./-]+\.py):(?P<start>\d+)(?:-(?P<end>\d+))?")


def call_gatekeeper(
    gatekeeper: GatekeeperInterface | None,
    provider: str,
    prompt: str,
) -> ProviderResponse:
    """Call the configured gatekeeper or return an offline placeholder."""
    if gatekeeper is None:
        return ProviderResponse(text="", provider=provider)
    return gatekeeper.send(provider, [{"role": "user", "content": prompt}])


def merge_tokens(state: Mapping[str, Any], response: ProviderResponse) -> TokenMetrics:
    """Merge response token counts into state token usage."""
    current = state.get("token_usage", TokenMetrics())
    return TokenMetrics(
        input_tokens=current.input_tokens + response.input_tokens,
        output_tokens=current.output_tokens + response.output_tokens,
        total_tokens=current.total_tokens + response.input_tokens + response.output_tokens,
        provider=response.provider or current.provider,
        model=response.model or current.model,
    )


def call_llm(
    deps: NodeDeps,
    state: AgentState,
    node_name: str,
    prompt: str,
) -> ProviderResponse:
    """Call the configured LLM for a node through the shared gatekeeper path."""
    _ = state, node_name
    return call_gatekeeper(deps.gatekeeper, deps.provider, prompt)


def state_with_tokens(state: AgentState, response: ProviderResponse) -> AgentState:
    """Return state with response token usage accumulated."""
    return {**state, "token_usage": merge_tokens(state, response)}


def assistant_message(node_name: str, content: str) -> dict[str, str]:
    """Build a consistent assistant message record for optional node traces."""
    return {"role": "assistant", "name": node_name, "content": content}


def context_for_prompt(state: Mapping[str, Any]) -> str:
    """Return mode-specific investigation context for shared LLM prompts."""
    if state.get("mode") == "naive":
        return str(state.get("source_context", ""))
    graph = str(state.get("graph_context", ""))
    vault = str(state.get("vault_context", ""))
    return f"{graph}\n\n{vault}".strip()


def parse_suspects(text: str) -> list[Suspect]:
    """Parse file:line-line references from model text into suspects."""
    suspects: list[Suspect] = []
    for match in _SUSPECT_RE.finditer(text):
        start = int(match.group("start"))
        end = int(match.group("end") or start)
        suspects.append(
            Suspect(
                file_path=match.group("file"),
                line_start=start,
                line_end=end,
                score=1.0,
                reason=text[max(match.start() - 40, 0) : match.end() + 80].strip(),
            )
        )
    return suspects
