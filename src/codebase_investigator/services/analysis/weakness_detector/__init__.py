"""Multi-signal weakness detector package."""

from codebase_investigator.services.analysis.weakness_detector.config import (
    DependencyPathRequirement,
    WeaknessConfig,
    config_from_dict,
)
from codebase_investigator.services.analysis.weakness_detector.detector import WeaknessDetector
from codebase_investigator.services.analysis.weakness_detector.models import (
    EvidenceAnchor,
    EvidenceConfidence,
    RelationshipKey,
    ScoreComponents,
    Severity,
    SourceValidation,
    ValidationStatus,
    WeaknessFinding,
    WeaknessReport,
    WeaknessSignal,
)

__all__ = [
    "DependencyPathRequirement",
    "EvidenceAnchor",
    "EvidenceConfidence",
    "RelationshipKey",
    "ScoreComponents",
    "Severity",
    "SourceValidation",
    "ValidationStatus",
    "WeaknessConfig",
    "WeaknessDetector",
    "WeaknessFinding",
    "WeaknessReport",
    "WeaknessSignal",
    "config_from_dict",
]
