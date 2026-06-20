from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, Field

from google.adk import Context, Workflow
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.events import Event, EventActions, RequestInput
from google.adk.workflow import Edge, node

# --- 1. Structured Data Schema ---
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
@node
def approve_node(ctx: Context, node_input: Any):
    amount = ctx.state.get('parsed_expense', {}).get('amount', 0.0)
    yield Event(message=f"✅ SUCCESS: Expense for ${amount} has been approved and logged.")

@node
def reject_node(ctx: Context, node_input: Any):
    amount = ctx.state.get('parsed_expense', {}).get('amount', 0.0)
    yield Event(message=f"❌ DENIED: Expense for ${amount} was rejected by management.")

# --- 5. Graph Definition ---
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
