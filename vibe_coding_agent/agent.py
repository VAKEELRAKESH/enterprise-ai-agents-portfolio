"""Vibe Coding Agent - built with Google Agent Development Kit (ADK) 2.0 graph Workflow API."""

from typing import Any
from google.adk import Agent, Workflow
from google.adk.events import RequestInput
from google.adk.workflow import node


@node()
def process_input(node_input: str) -> str:
    """Pre-processes the user query before passing it to the agent."""
    if not node_input:
        return "Please tell me a joke."
    return node_input


# Main LLM assistant agent
assistant_agent = Agent(
    name="assistant_agent",
    model="gemini-2.0-flash",
    description="A creative assistant that generates responses.",
    instruction=(
        "You are a helpful assistant. Generate a polite, creative, "
        "and structured response to the user's request."
    ),
)


@node(rerun_on_resume=True)
async def human_approval(ctx: Any, node_input: str) -> Any:
    """Pauses execution to ask for human confirmation of the agent's output."""
    # Check if we have already received the resume input
    resume_input = ctx.resume_inputs.get("approve_response")

    if not resume_input:
        # Pause the workflow and ask for input
        yield RequestInput(
            interrupt_id="approve_response",
            message=f"Agent generated response:\n---\n{node_input}\n---\nDo you want to output this response? (yes/no):",
        )
        return

    # Process the user's decision
    if resume_input.strip().lower() in ("yes", "y", "approve", "ok"):
        yield f"Approved output:\n{node_input}"
    else:
        yield "Action rejected by user."


# Defining the workflow graph using nodes and edges
root_agent = Workflow(
    name="vibe_coding_workflow",
    description="A workflow utilizing function nodes, agent nodes, and human-in-the-loop approval.",
    edges=[
        ("START", process_input),
        (process_input, assistant_agent),
        (assistant_agent, human_approval),
    ],
)
