"""Tests for WorkflowBuilder — assembles LangGraph debugging workflow.

Tests that the WorkflowBuilder registers the 7 work nodes plus the terminal
``finish`` node and configures the control flow edges including the retry loop.
"""

from unittest.mock import patch

from codebase_investigator.services.agent.deps import NodeDeps
from codebase_investigator.services.agent.workflow import FINISH_NODE, NODE_SEQUENCE, WorkflowBuilder, build_nodes


class TestWorkflowBuilderBuild:
    """Tests for WorkflowBuilder.build method."""

    def test_build_returns_compiled_graph(self) -> None:
        """Test that build() returns the compiled graph."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            result = builder.build()
            assert result is mock_sg.return_value.compile()

    def test_build_adds_all_nodes(self) -> None:
        """Test that build() adds the 7 work nodes and the finish node."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            add_nodes_calls = mock_sg.return_value.add_node.call_count
            # knowledge, analysis, suspect, inspect, rootcause, fix, verify + finish
            assert add_nodes_calls == 8

    def test_build_nodes_preserves_workflow_order(self) -> None:
        """Node factory returns the same ordered workflow sequence."""
        assert tuple(build_nodes(NodeDeps()).keys()) == (*NODE_SEQUENCE, FINISH_NODE)

    def test_build_adds_all_edges(self) -> None:
        """Test that build() adds all control flow edges."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            add_edge_calls = mock_sg.return_value.add_edge.call_count
            # START + 4 unconditional work edges + finish→END; inspect, fix and
            # verify leave through conditional edges
            assert add_edge_calls == 6

    def test_build_compiles_graph(self) -> None:
        """Test that build() compiles the graph."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            mock_sg.return_value.compile.assert_called_once()


class TestWorkflowBuilderNodes:
    """Tests for WorkflowBuilder.add_nodes method."""

    def test_adds_knowledge_node(self) -> None:
        """Test that the knowledge node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            # Check that add_node was called with 'knowledge'
            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "knowledge" in node_names

    def test_adds_analysis_node(self) -> None:
        """Test that the analysis node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "analysis" in node_names

    def test_adds_suspect_node(self) -> None:
        """Test that the suspect node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "suspect" in node_names

    def test_adds_inspect_node(self) -> None:
        """Test that the inspect node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "inspect" in node_names

    def test_adds_rootcause_node(self) -> None:
        """Test that the rootcause node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "rootcause" in node_names

    def test_adds_fix_node(self) -> None:
        """Test that the fix node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "fix" in node_names

    def test_adds_verify_node(self) -> None:
        """Test that the verify node is registered."""
        with patch("codebase_investigator.services.agent.workflow.StateGraph") as mock_sg:
            builder = WorkflowBuilder()
            builder.build()

            node_names = [call[0][0] for call in mock_sg.return_value.add_node.call_args_list]
            assert "verify" in node_names
