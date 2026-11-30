"""SDK demo-operation mixin: the keyless offline investigation.

Exposes the existing Phase 7 runner (``codebase_investigator.phase7``) through the SDK so the
CLI can offer a first run that needs no API key. The runner drives the real
LangGraph workflow with scripted model responses at the gatekeeper boundary,
on a copy of the target, so committed fixtures are never modified.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from codebase_investigator.services.agent.limits import verification_timeout_from_config
from codebase_investigator.shared.types_results import InvestigationResult

_DEFAULT_TARGET = "./graph-home/.graphify/repos/andela/buggy-python"
_DEFAULT_GRAPH_HOME = "./graph-home"
_DEFAULT_GRAPH_SUBDIR = "graphify-out"
_DEFAULT_VAULT = "./obsidian"


class DemoOpsMixin:
    """Public SDK method for the deterministic, keyless demonstration."""

    _config: dict[str, Any]

    def run_offline_demo(self, output_dir: str | Path) -> InvestigationResult:
        """Investigate the bundled mutable-default bug without a model provider.

        Args:
            output_dir: Directory that receives the work copy of the target
                (``runs/phase7-investigation/target``), ``result.json`` and
                ``reports/bug_analysis.md``.

        Returns:
            The investigation result, including the applied diff, the
            outcome of the targeted verification command (bounded by
            ``agent.verification_timeout_seconds``) and the termination reason.
        """
        from codebase_investigator.phase7 import run_phase7_investigation

        paths = self._config.get("paths", {})
        graphify = self._config.get("graphify", {})
        graph = (
            Path(graphify.get("graph_home", _DEFAULT_GRAPH_HOME))
            / graphify.get("output_subdir", _DEFAULT_GRAPH_SUBDIR)
            / "graph.json"
        )
        out = Path(output_dir)
        return run_phase7_investigation(
            target_path=Path(paths.get("target_codebase", _DEFAULT_TARGET)),
            graph_path=graph,
            vault_path=Path(self._config.get("vault", {}).get("output_dir", _DEFAULT_VAULT)),
            reports_dir=out / "reports",
            artifacts_dir=out,
            verification_timeout_seconds=verification_timeout_from_config(self._config.get("agent", {})),
        )
