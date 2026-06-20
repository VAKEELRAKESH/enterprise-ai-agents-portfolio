import pytest
from unittest.mock import MagicMock
from google.adk import Context
from google.adk.events import RequestInput
from app.agent import route_expense

def run_generator_node(func, ctx, node_input):
    gen = func(ctx, node_input)
    yielded_events = []
    try:
        while True:
            val = next(gen)
            yielded_events.append(val)
    except StopIteration as e:
        return e.value, yielded_events

def test_route_expense_under_50():
    # Mock context
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 45.0, "category": "travel"}}
    ctx.resume_inputs = {}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result == "approved"
    assert len(yielded) == 0

def test_route_expense_over_50_requires_approval():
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
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 120.0, "category": "software"}}
    ctx.resume_inputs = {"manager_approval": "approve"}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result == "approved"
    assert len(yielded) == 0

def test_route_expense_over_50_rejected_by_manager():
    ctx = MagicMock(spec=Context)
    ctx.state = {"parsed_expense": {"amount": 120.0, "category": "software"}}
    ctx.resume_inputs = {"manager_approval": "reject"}
    
    # Run node original function
    result, yielded = run_generator_node(route_expense._func, ctx, None)
    
    assert result == "rejected"
    assert len(yielded) == 0
