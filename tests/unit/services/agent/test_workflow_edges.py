"""Tests for WorkflowBuilder edges and verify routing."""

from unittest.mock import patch

from codebase_investigator.services.agent.nodes.verify import VerificationNode
from codebase_investigator.services.agent.workflow import WorkflowBuilder


class TestWorkflowBuilderEdges:
    """Tests for WorkflowBuilder.add_edges method."""

    def test_linear_flow_edges(self) -> None:
        """Test that the linear flow edges are configured."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            edge_calls = [call[0] for call in mock_sg.return_value.add_edge.call_args_list]
            edge_pairs = [(edge[0], edge[1]) for edge in edge_calls]
            assert ("knowledge", "analysis") in edge_pairs
            assert ("analysis", "suspect") in edge_pairs
            assert ("suspect", "inspect") in edge_pairs
            assert ("rootcause", "fix") in edge_pairs
            assert ("finish", "__end__") in edge_pairs
            conditional = {
                call[0][0]: call[0][2] for call in mock_sg.return_value.add_conditional_edges.call_args_list
            }
            assert conditional["inspect"] == {"continue": "rootcause", "blocked": "finish"}
            assert conditional["fix"] == {"continue": "verify", "blocked": "finish"}

    def test_retry_loop_edge(self) -> None:
        """Test that verify retries to suspect and otherwise ends through finish."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            calls = mock_sg.return_value.add_conditional_edges.call_args_list
            verify = next(call[0] for call in calls if call[0][0] == "verify")
            assert verify[2] == {"retry": "suspect", "end": "finish"}

    def test_start_and_end_edges(self) -> None:
        """Test that START edge and END routing are configured."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            edge_calls = [call[0] for call in mock_sg.return_value.add_edge.call_args_list]
            edge_pairs = [(edge[0], edge[1]) for edge in edge_calls]
            assert ("__start__", "knowledge") in edge_pairs
            assert mock_sg.return_value.add_conditional_edges.call_count == 3
            # END is reached only through the finish node, never directly from verify
            routes = [call[0][2] for call in mock_sg.return_value.add_conditional_edges.call_args_list]
            assert all("__end__" not in mapping.values() for mapping in routes)


class TestVerifyRoute:
    """Tests for the bounded verify to suspect retry routing."""

    def test_retries_when_failed_under_limit(self) -> None:
        builder = WorkflowBuilder(max_iterations=5)
        state = {"test_results": {"failed": 2}, "iterations": 1}
        assert builder._verify_route(state) == "retry"

    def test_stops_at_max_iterations_even_when_failing(self) -> None:
        builder = WorkflowBuilder(max_iterations=3)
        state = {"test_results": {"failed": 2}, "iterations": 3}
        assert builder._verify_route(state) == "end"

    def test_ends_when_verification_passed(self) -> None:
        builder = WorkflowBuilder()
        state = {"test_results": {"passed": True, "failed": 0}, "iterations": 1}
        assert builder._verify_route(state) == "end"

    def test_missing_passed_flag_is_not_success(self) -> None:
        """A record with failed == 0 but no passed flag is retried, not accepted."""
        builder = WorkflowBuilder()
        state = {"test_results": {"failed": 0}, "iterations": 0}
        assert builder._verify_route(state) == "retry"

    def test_timeout_is_not_retried(self) -> None:
        builder = WorkflowBuilder(max_iterations=5)
        state = {"test_results": {"failed": 1, "timed_out": True, "error_kind": "timeout"}, "iterations": 1}
        assert builder._verify_route(state) == "end"

    def test_verify_node_increments_iterations(self) -> None:
        result = VerificationNode(command=["true"])({"iterations": 2})
        assert result["iterations"] == 3
        assert result["test_results"]["passed"] is True
