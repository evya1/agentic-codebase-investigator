"""Shared package — contracts and types for cross-cutting infrastructure.

This package defines the **contract layer** for shared infrastructure:
- **Version**: Single source of truth for project version (T2.01)
- **Types**: Pure data classes for graph, metrics, and results (T2.02)
- **ConfigManagerInterface**: Contract for config loading (T2.03, impl in P4)
- **GatekeeperInterface**: Contract for API call routing (T2.04, impl in P4)
- **TokenTrackerInterface**: Contract for token tracking (T2.05, impl in P6)

All interfaces are abstract base classes (ABCs). Concrete implementations
will be provided in later phases where the contracts are consumed.

## Import Guide

```python
# Types (already implemented)
from codebase_investigator.shared import GraphData, TokenMetrics, RunMetrics, ...

# Interfaces (contracts only)
from codebase_investigator.shared import ConfigManagerInterface, GatekeeperInterface, TokenTrackerInterface

# Version
from codebase_investigator.shared import __version__
```
"""

from codebase_investigator.shared.config import ConfigManagerInterface
from codebase_investigator.shared.gatekeeper import GatekeeperInterface
from codebase_investigator.shared.token_tracker import TokenTrackerInterface
from codebase_investigator.shared.types import Community, Entity, GraphData, Relationship
from codebase_investigator.shared.types_metrics import (
    ComparisonMetrics,
    ComparisonReport,
    RunMetrics,
    TokenMetrics,
)
from codebase_investigator.shared.types_outcome import TerminationReason
from codebase_investigator.shared.types_results import (
    InvestigationResult,
    PipelineResult,
    ProviderResponse,
    Suspect,
)
from codebase_investigator.shared.version import __version__

__all__ = [
    # Version
    "__version__",
    # Config contract — actual impl in Phase 4
    "ConfigManagerInterface",
    # Gatekeeper contract — actual impl in Phase 4
    "GatekeeperInterface",
    # Token tracker contract — actual impl in Phase 6
    "TokenTrackerInterface",
    # Graph types (T2.02)
    "Community",
    "Entity",
    "GraphData",
    "Relationship",
    # Metrics types (T2.02)
    "TokenMetrics",
    "RunMetrics",
    "ComparisonMetrics",
    "ComparisonReport",
    # Result types (T2.02)
    "ProviderResponse",
    "Suspect",
    "InvestigationResult",
    "PipelineResult",
    # Termination outcome of an investigation run
    "TerminationReason",
]
