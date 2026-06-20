"""Tests for AnalysisService facade."""

from codebase_investigator.services.analysis.service import AnalysisService
from codebase_investigator.shared.types import Entity, GraphData, InvestigationResult


def test_analysis_service_reverse_engineer_and_report() -> None:
    service = AnalysisService()
    graph = GraphData(entities=[Entity("OrderService", "class", "order.py")])
    investigation = InvestigationResult(root_cause="missing validation")

    architecture = service.reverse_engineer(graph)
    report = service.report(investigation)

    assert "Architecture Analysis" in architecture
    assert "missing validation" in report


def test_analysis_service_identify_patterns_returns_list() -> None:
    service = AnalysisService()
    graph = GraphData(entities=[Entity("OrderService", "class", "order.py")])
    patterns = service.identify_patterns(graph)
    assert isinstance(patterns, list)
