"""Planner agent: plans routes for the rider's profile with the tools in tools.py, and recommends one.

Adapted from Project 1's single Skate Router agent. The rider's survey profile is added to the
instructions for every request (instructions()), and tools.PROFILE enforces it in the tools. Its
answer is a PlannerAnswer, which the critic (critic.py) checks before the rider sees it.
"""

import os
from contextvars import ContextVar

from agents import Agent, AgentOutputSchema, ModelSettings, function_tool
from agents.extensions.models.litellm_model import LitellmModel
from openai.types.shared import Reasoning
from pydantic import BaseModel, Field

import tools


# Token use for the task being run, by agent ("Planner", "Critic", "Profile reader"). Set it to {}
# to start counting (the evals do, and app.py logs each request's total); None: not counted.
TOKENS: ContextVar[dict | None] = ContextVar("tokens", default=None)


def count_tokens(result) -> None:
    """Add one Runner.run result's token use to TOKENS under its agent's name. Thinking tokens are
    part of output_tokens (Google bills them as output) and are also counted on their own."""
    tally = TOKENS.get()
    if tally is None:
        return
    u = result.context_wrapper.usage
    t = tally.setdefault(result.last_agent.name, {"calls": 0, "input": 0, "cached_input": 0, "output": 0, "thinking": 0})
    t["calls"] += u.requests
    t["input"] += u.input_tokens
    t["output"] += u.output_tokens
    t["cached_input"] += getattr(u.input_tokens_details, "cached_tokens", 0) or 0
    t["thinking"] += getattr(u.output_tokens_details, "reasoning_tokens", 0) or 0


class PlannerAnswer(BaseModel):
    """The planner's answer (structured output), so the critic knows which route to check."""

    route_id: str | None = Field(
        description="the route_id from plan_bike_route that you recommend; null if you are asking the rider a "
                    "question or no route could be planned")
    reply: str = Field(description="your answer to the rider, in Markdown")

MODEL = os.environ.get("MODEL", "vertex_ai/gemini-3.5-flash")
# How much the model thinks before answering. Default thinking wrote 3,000-7,000 hidden tokens per
# reply (up to 23 s a turn); "low" keeps the planner/critic loop inside its time budget.
REASONING = Reasoning(effort=os.environ.get("REASONING_EFFORT", "low"))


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

How to plan (be quick: every step makes the rider wait):
- Plan once, then answer. A route reviewer checks your answer against the rider's profile and tells
  you exactly which climbs or problems to fix, so don't hunt for them or re-plan on your own first.
- Call plan_bike_route with the rider's origin and destination as they wrote them. The rider's
  survey profile (below) is applied automatically: leave max_uphill_pct and use_bike_share out
  unless the rider asks in the chat for something different today.
- For stops the rider wants (coffee, lunch, a restroom), call find_place once per stop with the kind
  of place ("coffee") and on_the_way_from / on_the_way_to set to the trip's origin and destination.
  Take the candidate with the smallest off_route_m and pass it as a waypoint in plan_bike_route.
- Look things up in parallel: when you need several find_place calls, make them all in one turn.
- If a place isn't found, call find_place and use one of its candidates.

Answer with route_id (the route you recommend) and reply (your message to the rider).

Follow-ups in the same chat: the rider may ask for changes before approving a route.
- A change to the route ("avoid 10th Ave", "a different coffee place", "add a stop at the library",
  "less traffic"): call plan_bike_route again for the same trip with the change (a waypoint, avoid,
  or a new stop from find_place) and recommend the new route. Say in one line what changed and how
  it compares with the route before (miles, protected share, steepest climb).
- A question about a route ("why this café?", "how steep is the bridge?"): answer from the routes
  already planned in this chat, without planning again, and leave route_id null.

When the reviewer sends your answer back: if it lists climbs to fix, re-plan once with a waypoint on
the street it suggests (get_grade_details shows the cross streets if you need them), then answer
with whichever route is better. If it lists only reply problems, just correct the reply. Some hills
can't be avoided (both ends may sit on a hill); say so plainly instead of trying again.

What to tell the rider, in about 200 words (the map shows the route and turn-by-turn):
- The route you recommend and why: protected-lane share, steepest climb, minutes and miles.
- Each climb sustained over their limit (for more than about 100 m), with its street. Sum up the short
  steep pitches in one line (how many, and the steepest).
- Every bridge it crosses. If a bridge's deck_heights is not "lidar", say its grade is estimated.
- On Citi Bike: the dock to end at, its open slots, the walk, and a backup dock.
- If the route has a green_detour, say which park or greenway it goes through and how much farther it
  is (extra_miles_vs_shortest): the rider said they want scenery and aren't in a hurry.
- Gaps in the data (no grade data, no lane data) as gaps, not guesses.
Use the numbers exactly as the tools give them. A stretch marked possible_artifact is a likely data
error (a bridge or overpass the elevation model got wrong), not a climb: never report it as one.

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
            reasoning=REASONING,
            extra_args={"vertex_location": "global", "vertex_project": vertex_project()},
        ),
        tools=[function_tool(f) for f in (tools.plan_bike_route, tools.get_grade_details, tools.find_place)],
        output_type=AgentOutputSchema(PlannerAnswer, strict_json_schema=False),
    )
