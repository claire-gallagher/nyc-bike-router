"""The rider survey and the structured profile it turns into. STUB.

Fixed survey questions map straight to routing and scoring parameters with no model call. The one
free-text question ("mood, notes, stops") goes to the model, which must return a schema-checked
ProfileTweaks object (structured output), not prose.
"""

from typing import Literal

from pydantic import BaseModel, Field

Level = Literal["beginner", "intermediate", "advanced"]


class SurveyAnswers(BaseModel):
    """What the rider fills in before planning. TODO: finalize the questions."""

    region: Literal["nyc"] = "nyc"  # other regions show as "coming soon" in the UI
    use_bike_share: bool = True  # adds walk-to-dock and dock-to-walk legs (Citi Bike)
    destination: str | None = None
    steepness: Level = "beginner"
    speed_vs_comfort: float = Field(0.5, ge=0, le=1, description="0 = shortest, 1 = safest even if longer")
    vegetation: float = Field(0.0, ge=0, le=1, description="preference for tree-lined and park segments")
    notes: str = ""  # free text: mood, constraints, stops ("coffee on the way")


class NamedStop(BaseModel):
    query: str  # something places.resolve can look up
    reason: str


class ProfileTweaks(BaseModel):
    """What the model may change based on the free-text notes. Returned as structured output."""

    protected_lane_weight: float | None = Field(None, ge=0, le=1)
    hill_weight: float | None = Field(None, ge=0, le=1)
    stops: list[NamedStop] = []
    explanation: str = ""  # shown to the rider: what was changed and why


class RiderProfile(BaseModel):
    """Everything the planner, critic, and scorer read about the rider."""

    max_uphill_pct: float
    max_downhill_pct: float
    protected_lane_weight: float = Field(0.8, ge=0, le=1)
    hill_weight: float = Field(0.5, ge=0, le=1)
    speed_kmh: float = 15
    max_detour_ratio: float = 1.3  # how much longer than the shortest route a safer one may be
    use_bike_share: bool = True
    stops: list[NamedStop] = []

    def costing(self) -> dict:
        """Keyword arguments for stadia.compute_bike_routes. TODO: calibrate the mapping."""
        return {
            "use_roads": round(1 - self.protected_lane_weight, 2),
            "use_hills": round(1 - self.hill_weight, 2),
            "speed_kmh": self.speed_kmh,
        }


def from_survey(answers: SurveyAnswers) -> RiderProfile:
    """Deterministic part: fixed answers to parameters. TODO: speed_vs_comfort, vegetation."""
    from grade import RIDER_LEVELS

    limits = RIDER_LEVELS[answers.steepness]
    return RiderProfile(**limits, use_bike_share=answers.use_bike_share)


def apply_tweaks(profile: RiderProfile, tweaks: ProfileTweaks) -> RiderProfile:
    """Merge the model's structured tweaks into the profile. TODO: call the model to get tweaks."""
    update = {k: v for k, v in tweaks.model_dump(exclude={"explanation"}).items() if v not in (None, [])}
    return profile.model_copy(update=update)
