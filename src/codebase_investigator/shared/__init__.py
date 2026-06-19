"""Shared package — gatekeeper, config, version, token tracking, types.

Re-exports all types from sub-modules for convenient single-import usage.
"""

from codebase_investigator.shared.types import Community, Entity, GraphData, Relationship
from codebase_investigator.shared.types_metrics import (
    ComparisonMetrics,
    ComparisonReport,
    RunMetrics,
    TokenMetrics,
)
from codebase_investigator.shared.types_results import (
    InvestigationResult,
    PipelineResult,
    ProviderResponse,
    Suspect,
)

__all__ = [
    "Community",
    "Entity",
    "GraphData",
    "Relationship",
    "TokenMetrics",
    "RunMetrics",
    "ComparisonMetrics",
    "ComparisonReport",
    "ProviderResponse",
    "Suspect",
    "InvestigationResult",
    "PipelineResult",
]
