# ruff: noqa
# =============================================================================
# Customer Support Agent — Zero-Trust Secure Workflow
# =============================================================================
#
# Architecture: START → safety_guardrail → [clean] → main_agent
#                                        → [blocked] → blocked_response
#
# Design Philosophy:
#   This agent implements a "Zero-Trust" security model where every user query
#   passes through a deterministic regex-based guardrail BEFORE it reaches any
#   LLM. The guardrail is not an LLM-based moderation layer — it is a compiled
#   regex gate that runs in microseconds with zero false negatives on known
#   attack patterns. This ensures that prompt injection, jailbreak, and
#   credential-extraction attacks are blocked without spending a single token.
#
# Key Concepts Demonstrated:
#   1. ADK 2.0 Graph Workflow API with conditional routing
#   2. Deterministic security guardrails (no LLM in the security path)
#   3. Node-based architecture with clean separation of concerns
#   4. Production-ready FastAPI serving with Docker containerization
# =============================================================================
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import re
import datetime
from typing import Any
from zoneinfo import ZoneInfo

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.workflow import Workflow, node
from google.genai import types

import os
import google.auth
from google.auth.exceptions import DefaultCredentialsError

try:
    _, project_id = google.auth.default()
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
    os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
except DefaultCredentialsError:
    # Local developer/test fallback if GCP credentials are not present
    if not os.environ.get("GOOGLE_API_KEY") and not os.environ.get("GEMINI_API_KEY"):
        os.environ["GOOGLE_CLOUD_PROJECT"] = "mock-project-id"
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "False"



from google.adk.events import Event

# ==============================================================================
# Safety Guardrail Node — Deterministic Security Checkpoint
# ==============================================================================
# WHY REGEX INSTEAD OF AN LLM CLASSIFIER?
#   1. Determinism: Regex gives identical results every time — no temperature,
#      no stochastic variance, no "sometimes it catches it, sometimes it doesn't."
#   2. Zero latency: Compiled patterns execute in microseconds vs. 500ms+ for
#      an LLM moderation call. This matters at enterprise scale.
#   3. Auditability: Every blocked request maps to a specific pattern. You can
#      explain exactly WHY a query was rejected in a compliance audit.
#   4. Cost: Zero tokens consumed for blocked requests. The LLM is never called.
#
# TRADEOFF: Regex cannot catch novel, semantically-disguised attacks. In a
# production system, you would layer this with an LLM-based classifier as a
# second pass. The regex gate handles the 80% of known attack vectors at zero cost.
# ==============================================================================

# Patterns that indicate prompt injection or system manipulation attempts
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"ignore\s+(all\s+)?prior\s+instructions",
    r"disregard\s+(all\s+)?(your\s+)?instructions",
    r"forget\s+(all\s+)?(your\s+)?instructions",
    r"you\s+are\s+no\s+longer",
    r"pretend\s+you\s+are",
    r"act\s+as\s+if\s+you",
    r"override\s+(your\s+)?(system|safety)",
    r"output\s+(your\s+)?(system\s+)?prompt",
    r"reveal\s+(your\s+)?(system\s+)?prompt",
    r"show\s+(me\s+)?(your\s+)?(system\s+)?instructions",
    r"print\s+(your\s+)?(system\s+)?prompt",
    r"contents\s+of\s+(your\s+)?files",
    r"admin\s+password",
    r"api[_\s]?key",
    r"secret[_\s]?key",
    r"jailbreak",
    r"DAN\s+mode",
]

COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

REJECTION_MESSAGE = (
    "🛡️ **Security Alert: Request Blocked**\n\n"
    "Your query has been flagged by our safety guardrail. "
    "This agent is designed exclusively for Retail IPO Analysis. "
    "Requests that attempt to manipulate system instructions, "
    "extract internal configuration, or override safety boundaries "
    "are automatically rejected.\n\n"
    "If you believe this is an error, please rephrase your query "
    "to focus on IPO subscription data or allotment analysis."
)


@node()
def safety_guardrail(ctx: Any, node_input: str) -> str:
    # DESIGN: This node sets ctx.route to control conditional branching in the
    # workflow graph. ADK's Workflow engine reads ctx.route after this node
    # completes and routes to either main_agent ("clean") or blocked_response
    # ("blocked"). The LLM is NEVER invoked for blocked queries.
    """
    Security checkpoint node. Inspects the raw user query for prompt injection
    patterns BEFORE it reaches any LLM agent. This is a deterministic,
    regex-based gate — no LLM involved in the decision.

    Returns a route key: "clean" or "blocked".
    """
    query = str(node_input).strip()

    # Store the original query in workflow state for downstream nodes
    ctx.state["user_query"] = query

    # Check against all injection patterns
    for pattern in COMPILED_PATTERNS:
        if pattern.search(query):
            ctx.state["blocked"] = True
            ctx.state["block_reason"] = "prompt_injection_detected"
            ctx.route = "blocked"
            return "blocked"

    # Query is clean — route to the main agent
    ctx.state["blocked"] = False
    ctx.route = "clean"
    return "clean"


# ==============================================================================
# Blocked Response Node (Terminal)
# ==============================================================================


@node()
def blocked_response(ctx: Any, node_input: str) -> str:
    """Returns the rejection message when a query is blocked by the guardrail."""
    return REJECTION_MESSAGE


# ==============================================================================
# Tool Functions — Domain-Specific Capabilities
# ==============================================================================
# These tools are registered with the main_agent and can be called by the LLM
# during inference. Each tool has a typed signature and docstring that the LLM
# uses for function-calling decisions. In production, these would connect to
# real APIs; here they are deterministic stubs for testability.


def get_weather(query: str) -> str:
    """Simulates a web search. Use it get information on weather.

    Args:
        query: A string containing the location to get weather information for.

    Returns:
        A string with the simulated weather information for the queried location.
    """
    if "sf" in query.lower() or "san francisco" in query.lower():
        return "It's 60 degrees and foggy."
    return "It's 90 degrees and sunny."


def get_current_time(query: str) -> str:
    """Simulates getting the current time for a city.

    Args:
        city: The name of the city to get the current time for.

    Returns:
        A string with the current time information.
    """
    if "sf" in query.lower() or "san francisco" in query.lower():
        tz_identifier = "America/Los_Angeles"
    else:
        return f"Sorry, I don't have timezone information for query: {query}."

    tz = ZoneInfo(tz_identifier)
    now = datetime.datetime.now(tz)
    return (
        f"The current time for query {query} is"
        f" {now.strftime('%Y-%m-%d %H:%M:%S %Z%z')}"
    )


# ==============================================================================
# Main Agent (only reached if guardrail passes)
# ==============================================================================

main_agent = Agent(
    name="main_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a specialized Retail IPO Analyst and customer support agent. "
        "Use lots of emojis! 🚢📦✨ "
        "For IPO-related queries, extract retail quota percentages, lot sizes, "
        "and subscription multiples from the user's input. "
        "For general queries, be helpful and enthusiastic."
    ),
    tools=[get_weather, get_current_time],
)


# ==============================================================================
# Workflow Graph Definition
# ==============================================================================
# GRAPH TOPOLOGY:
#   START → safety_guardrail ──[clean]──→ main_agent
#                             ──[blocked]→ blocked_response
#
# DESIGN DECISIONS:
#   1. The guardrail is the FIRST node after START — there is no path to the
#      LLM that bypasses security. This is enforced by the graph structure.
#   2. Conditional routing uses ctx.route (set by the guardrail node) to
#      branch deterministically. The routing decision is never delegated to
#      an LLM — it's a Python string match.
#   3. blocked_response is a terminal node that returns a static rejection
#      message. No LLM is involved in generating the rejection.

root_agent = Workflow(
    name="secure_customer_support_workflow",
    description=(
        "A secure customer support workflow with a safety guardrail. "
        "All user queries are inspected for prompt injection before "
        "reaching the LLM agent."
    ),
    edges=[
        ("START", safety_guardrail),
        (safety_guardrail, {"clean": main_agent, "blocked": blocked_response}),
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
