"""Unit tests for the Vibe Coding Agent Workflow."""

import pytest
from vibe_coding_agent.agent import process_input, root_agent


def test_process_input_empty():
    """Test process_input with empty input."""
    result = process_input._func("")
    assert result == "Please tell me a joke."


def test_process_input_with_content():
    """Test process_input preserves user content."""
    result = process_input._func("Help me write a Python function.")
    assert result == "Help me write a Python function."


def test_root_agent_workflow_configuration():
    """Test that the workflow root agent is properly configured."""
    assert root_agent is not None
    assert root_agent.name == "vibe_coding_workflow"
    assert len(root_agent.edges) == 3

