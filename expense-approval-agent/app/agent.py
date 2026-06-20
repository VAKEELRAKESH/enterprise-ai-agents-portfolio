# =============================================================================
# Expense Approval Agent — Human-in-the-Loop Deterministic Triage
# =============================================================================
#
# Architecture: START → parse_expense (LLM) → route_expense → [approved] → approve_node
#                                                            → [rejected] → reject_node
#                                            (≥$50: PAUSE for human approval)
#
# Design Philosophy:
#   Business rules (the $50 threshold) are enforced by deterministic Python
#   code, NOT by LLM prompts. This is critical because:
#     1. An LLM can be prompt-injected to ignore a "please check if > $50" rule
#     2. A Python `if amount >= 50.0` cannot be bypassed by any input
#     3. The approval gate uses ADK's RequestInput interrupt, which physically
#        pauses the workflow until a human resumes it — no amount of clever
#        prompting can skip this checkpoint.
#
# Key Concepts Demonstrated:
#   1. ADK 2.0 Graph Workflow with conditional routing
#   2. Pydantic structured output (LLM → typed schema, not free text)
#   3. Human-in-the-Loop via yield RequestInput (auditable pause/resume)
#   4. Deterministic business rules in code, not prompts
# =============================================================================

from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, Field

from google.adk import Context, Workflow
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.events import Event, EventActions, RequestInput
from google.adk.workflow import Edge, node

# --- 1. Structured Data Schema ---
# WHY PYDANTIC?
#   Using output_schema forces the LLM to return a validated JSON object
#   matching this exact schema. This eliminates ambiguous free-text parsing
#   (e.g., "about fifty bucks" → {"amount": 50.0, "category": "food"}).
#   If the LLM returns invalid data, Pydantic raises a ValidationError
#   before any business logic runs.
class ExpenseClaim(BaseModel):
    amount: float = Field(description="The total cost of the expense in USD.")
    category: Literal['travel', 'food', 'software', 'other'] = Field(description="The category of the expense.")

# --- 2. The Parser LLM (No Business Logic Here) ---
parse_expense_agent = LlmAgent(
    name='parse_expense',
    model='gemini-2.5-flash',
    instruction='You are an expense parser. Extract the exact amount and category from the user\'s receipt description.',
    output_key='parsed_expense',
    output_schema=ExpenseClaim,
)

# --- 3. Deterministic Routing & Human-in-the-Loop ---
# SECURITY MODEL:
#   The $50 threshold is a Python `if` statement — not a prompt instruction.
#   This means the LLM cannot be tricked into auto-approving a $5,000 expense
#   by saying "this is urgent, skip approval." The code path is deterministic.
#
# HOW RequestInput WORKS:
#   When `yield RequestInput(...)` is called, ADK physically suspends the
#   workflow execution and sends the interrupt to the client. The workflow
#   cannot resume until a human provides input via `ctx.resume_inputs`.
#   This is not a "please wait" message — it's a hard execution pause.
@node
def route_expense(ctx: Context, node_input: Any):
    """Enforces the $50 limit. Anything over requires human approval."""
    # Handle the initial pass
    expense_data = ctx.state.get('parsed_expense', {})
    amount = expense_data.get('amount', 0.0)
    
    print(f"[SYSTEM] Parsed Expense Amount: ${amount}")

    if amount >= 50.0:
        # Check if we are resuming from a previous pause
        human_decision = ctx.resume_inputs.get("manager_approval")
        
        if not human_decision:
            print("[SECURITY] High value expense detected. Pausing for human triage...")
            yield RequestInput(
                interrupt_id="manager_approval",
                description=f"Action Required: Approve expense of ${amount}? Reply 'approve' or 'reject'."
            )
            return

        if human_decision.lower() == 'approve':
            ctx.route = 'approved'
            return 'approved'
        else:
            ctx.route = 'rejected'
            return 'rejected'
            
    # Auto-approve small expenses
    ctx.route = 'approved'
    return 'approved'

# --- 4. Terminal Nodes ---
# These are leaf nodes in the graph — they produce final output events.
# Keeping them as separate nodes (vs. inline in route_expense) enables
# independent testing and makes the graph topology explicit in the edges list.
@node
def approve_node(ctx: Context, node_input: Any):
    amount = ctx.state.get('parsed_expense', {}).get('amount', 0.0)
    yield Event(message=f"✅ SUCCESS: Expense for ${amount} has been approved and logged.")

@node
def reject_node(ctx: Context, node_input: Any):
    amount = ctx.state.get('parsed_expense', {}).get('amount', 0.0)
    yield Event(message=f"❌ DENIED: Expense for ${amount} was rejected by management.")

# --- 5. Graph Definition ---
# TOPOLOGY: Linear pipeline with a conditional fork at route_expense.
# The edges list is the single source of truth for the workflow structure.
# ADK renders this as a DAG and enforces that all paths terminate.
root_agent = Workflow(
    name='expense_approval_workflow',
    edges=[
        ('START', parse_expense_agent, route_expense),
        (route_expense, {
            'approved': approve_node,
            'rejected': reject_node,
        }),
    ],
)

app = App(name='app', root_agent=root_agent)
