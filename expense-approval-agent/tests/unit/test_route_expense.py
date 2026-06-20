"""Unit tests for the Expense Approval Agent's deterministic routing logic.

These tests verify that the $50 threshold and Human-in-the-Loop triage
work correctly WITHOUT calling the live LLM. We mock the ADK Context and
test the route_expense node's generator directly.

WHY THESE TESTS MATTER:
  The $50 threshold is a critical financial control. If it fails, expenses
  could be auto-approved without human review. These tests prove that the
  deterministic gate works for all four cases:
    1. Under $50  → auto-approved (no human needed)
    2. Over $50, no human input yet → PAUSES (yields RequestInput)
    3. Over $50, manager approves → routed to approve_node
    4. Over $50, manager rejects → routed to reject_node
"""

import pytest
from unittest.mock import MagicMock
from google.adk import Context
from google.adk.events import RequestInput
from app.agent import route_expense

def run_generator_node(func, ctx, node_input):
    """Helper to exhaust a generator-based ADK node and capture yielded events."""
    gen = func(ctx, node_input)
    yielded_events = []
    try:
        while True:
            val = next(gen)
            yielded_events.append(val)
    except StopIteration as e:
        return e.value, yielded_events

def test_route_expense_under_50():
    """Expenses under $50 should be auto-approved without human intervention."""
    # Mock context
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 45.0, "category": "travel"}}
    ctx.resume_inputs = {}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result == "approved"
    assert len(yielded) == 0

def test_route_expense_over_50_requires_approval():
    """Expenses >= $50 should PAUSE the workflow and yield a RequestInput interrupt."""
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 120.0, "category": "software"}}
    ctx.resume_inputs = {}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result is None  # Resumed/suspended generator returns None on return statement before yielding finishes
    assert len(yielded) == 1
    assert isinstance(yielded[0], RequestInput)
    assert yielded[0].interrupt_id == "manager_approval"

def test_route_expense_over_50_approved_by_manager():
    """When a manager approves a paused expense, it should route to 'approved'."""
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 120.0, "category": "software"}}
    ctx.resume_inputs = {"manager_approval": "approve"}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result == "approved"
    assert len(yielded) == 0

def test_route_expense_over_50_rejected_by_manager():
    """When a manager rejects a paused expense, it should route to 'rejected'."""
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 120.0, "category": "software"}}
    ctx.resume_inputs = {"manager_approval": "reject"}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result == "rejected"
    assert len(yielded) == 0
