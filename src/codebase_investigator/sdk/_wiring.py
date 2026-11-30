"""Service wiring — constructs all concrete services from a config dict.

Extracted from InvestigatorSDK._build_services to keep sdk.py within the 150-line
limit while allowing the wiring logic to grow independently.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from codebase_investigator.services.agent.interface import AgentServiceInterface
from codebase_investigator.services.agent.limits import verification_timeout_from_config
from codebase_investigator.services.analysis.interface import AnalysisServiceInterface
from codebase_investigator.services.comparison.interface import ComparisonServiceInterface
from codebase_investigator.services.graph.interface import GraphServiceInterface
from codebase_investigator.services.vault.interface import VaultServiceInterface

ServiceTuple = tuple[
    GraphServiceInterface,
    VaultServiceInterface,
    AgentServiceInterface,
    ComparisonServiceInterface,
    AnalysisServiceInterface,
]


def build_services(config: dict[str, Any]) -> ServiceTuple:
    """Construct concrete service instances from a loaded config dict."""
    from codebase_investigator.services.agent import AgentService
    from codebase_investigator.services.analysis import AnalysisService
    from codebase_investigator.services.analysis.reverse_engineer import ReverseEngineer
    from codebase_investigator.services.comparison import ComparisonService
    from codebase_investigator.services.graph import GraphService
    from codebase_investigator.services.vault import VaultService
    from codebase_investigator.shared.gatekeeper import ApiGatekeeper

    vault_path = Path(config.get("vault", {}).get("output_dir", "./obsidian"))
    target_path = Path(config.get("paths", {}).get("target_codebase", "."))
    agent_config = config.get("agent", {})
    provider_config = config.get("provider", {})
    provider = provider_config.get("name", "openai")
    gatekeeper = ApiGatekeeper(
        rate_limits_path="config/rate_limits.json",
        provider_configs={provider: provider_config},
    )
    return (
        GraphService(),
        VaultService(vault_path),
        AgentService(
            target_path,
            max_iterations=int(agent_config.get("max_iterations", 5)),
            max_suspects=int(agent_config.get("max_suspects", 5)),
            context_limit=int(agent_config.get("context_window_tokens", 8000)),
            gatekeeper=gatekeeper,
            provider=provider,
            test_command=agent_config.get("test_command"),
            verification_timeout_seconds=verification_timeout_from_config(agent_config),
        ),
        ComparisonService(gatekeeper, provider),
        AnalysisService(reverse_engineer=ReverseEngineer(gatekeeper=gatekeeper, provider=provider)),
    )
