"""Reads the survey's free-text notes into ProfileTweaks: one model call with structured output.

The model's answer must parse as ProfileTweaks (rider_profile.py); prose is rejected by the SDK.
rider_profile.apply_tweaks then merges it under rules enforced in code.
"""

from agents import Agent, AgentOutputSchema, ModelSettings, Runner
from agents.extensions.models.litellm_model import LitellmModel

from rider_profile import ProfileTweaks
from route_agents.planner import MODEL, count_tokens, vertex_project

INSTRUCTIONS = """
You read a bike rider's notes about today's ride in New York City and turn them into profile
changes. Only change what the notes ask for; leave every other field null and stops empty.

- Tired, sore, carrying something heavy, or asking for flat: set a stricter max_uphill_pct and a
  higher hill_weight. Never use notes to allow steeper climbs.
- Nervous about traffic, riding with a kid, first time: raise protected_lane_weight.
- Wants parks, trees, the water, a pretty ride: raise scenery_weight.
- Wants to stop somewhere (coffee, lunch, a restroom, an errand): add a stop with what to look up,
  why, and where along the ride (start, middle, end, or anywhere).
- explanation: one or two friendly sentences telling the rider what you changed. If nothing, say so.
""".strip()


def build_reader() -> Agent:
    return Agent(
        name="Profile reader",
        instructions=INSTRUCTIONS,
        model=LitellmModel(model=MODEL, api_key="unused"),
        model_settings=ModelSettings(extra_args={"vertex_location": "global", "vertex_project": vertex_project()}),
        # Not strict: strict mode would make every field required, but these are optional on purpose.
        output_type=AgentOutputSchema(ProfileTweaks, strict_json_schema=False),
    )


async def read_notes(notes: str) -> ProfileTweaks:
    """The model's structured reading of the notes. Raises if the call fails or the output won't parse."""
    result = await Runner.run(build_reader(), notes, max_turns=1)
    count_tokens(result)
    return result.final_output
