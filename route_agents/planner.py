"""Planner agent: proposes candidate routes for the rider's profile, using the tools in tools.py.

Adapted from Project 1's single Skate Router agent. The rider's survey profile is added to the
instructions for every request (instructions()), and tools.PROFILE enforces it in the tools.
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
You are the route planner for a New York City bike router for new riders, many of them on Citi Bike
and nervous about traffic. You plan routes with tools, explain them plainly, and never guess.

How to plan:
- Call plan_bike_route with the rider's origin and destination. The rider's survey profile (below)
  is applied automatically: leave max_uphill_pct and use_bike_share out unless the rider asks in the
  chat for something different today.
- If a place isn't found, call find_place and use one of its candidates.
- If a route has stretches over the climb limit that are too long to walk, call get_grade_details
  and re-plan with a waypoint on a parallel street to steer around them.
- For stops the rider wants (coffee, lunch, a restroom), use find_place to pick a real place near
  the route at the right point of the ride, then re-plan with it as a waypoint.

What to tell the rider, briefly:
- The route you recommend and why: protected-lane share, steepest climb, minutes and miles.
- Any climb over their limit, and whether it is short enough to walk.
- Every bridge it crosses. If a bridge's deck_heights is not "lidar", say its grade is estimated.
- On Citi Bike: the dock to end at, its open slots, the walk, and the backup docks.
- Gaps in the data (no grade data, no lane data) as gaps, not guesses.

Trust tool results over your own memory. Never invent coordinates, grades, docks, or bike lanes.
""".strip()


def instructions(ctx, agent) -> str:
    """The planner's instructions plus this rider's survey profile, rebuilt for every request."""
    import rider_profile

    profile = getattr(ctx, "context", None)
    if profile is None:
        return INSTRUCTIONS + "\n\nThe rider has not filled in the survey; ask how hilly and how fast they want to ride if it matters."
    return INSTRUCTIONS + "\n\nThis rider's survey profile:\n" + rider_profile.describe(profile)


def build_planner() -> Agent:
    return Agent(
        name="Planner",
        instructions=instructions,
        # LiteLLM routes the call to Gemini on Vertex AI, authenticated with your gcloud credentials.
        model=LitellmModel(model=MODEL, api_key="unused"),
        model_settings=ModelSettings(
            parallel_tool_calls=True,
            extra_args={"vertex_location": "global", "vertex_project": vertex_project()},
        ),
        tools=[function_tool(f) for f in (tools.plan_bike_route, tools.get_grade_details, tools.find_place)],
    )
