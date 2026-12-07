"""Planner agent: proposes candidate routes for the rider's profile, using the tools in tools.py.

Adapted from Project 1's single Skate Router agent. The instructions below are a placeholder to be
rewritten for bikes and the generator/critic loop. TODO.
"""

import os

from agents import Agent, ModelSettings, function_tool
from agents.extensions.models.litellm_model import LitellmModel

import tools

MODEL = os.environ.get("MODEL", "vertex_ai/gemini-3.5-flash")


def vertex_project() -> str | None:
    """The GCP project for Vertex AI, stripped. Left to auto-detect, it can pick up a trailing
    carriage return on Windows and break the request URL."""
    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not project:
        import google.auth
        _, project = google.auth.default()
    return (project or "").strip() or None


INSTRUCTIONS = """
You are the planner for a New York City bike router. Placeholder instructions: TODO.

Plan routes with plan_bike_route using the rider's grade limits, look places up with find_place, and
use get_grade_details to steer around problem stretches. Trust tool results over your own memory and
never invent coordinates, grades, or bike-lane facts.
""".strip()


def build_planner() -> Agent:
    return Agent(
        name="Planner",
        instructions=INSTRUCTIONS,
        # LiteLLM routes the call to Gemini on Vertex AI, authenticated with your gcloud credentials.
        model=LitellmModel(model=MODEL, api_key="unused"),
        model_settings=ModelSettings(
            parallel_tool_calls=True,
            extra_args={"vertex_location": "global", "vertex_project": vertex_project()},
        ),
        tools=[function_tool(f) for f in (tools.plan_bike_route, tools.get_grade_details, tools.find_place)],
    )
