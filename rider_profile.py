"""The rider survey and the structured profile it turns into. STUB.

Fixed survey questions map straight to routing and scoring parameters with no model call. The one
free-text question ("mood, notes, stops") goes to the model, which must return a schema-checked
ProfileTweaks object (structured output), not prose.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Score = Annotated[int, Field(ge=1, le=5)]  # every survey scale runs 1-5; 3 is neutral


class SurveyAnswers(BaseModel):
    """What the rider fills in before planning: three 1-5 scores plus free-text notes."""

    region: Literal["nyc"] = "nyc"  # other regions show as "coming soon" in the UI
    use_bike_share: bool = True  # Citi Bike (adds walk-to-dock and dock-to-walk legs) or own bike
    destination: str | None = None
    elevation: Score = Field(3, description="how hilly the ride may be: 1 = flat, 5 = bring it on")
    speed: Score = Field(3, description="how much the fastest route matters: 1 = all day, 5 = running late")
    scenery: Score = Field(3, description="trees, parks, side streets away from arterials: 1 = don't care, 5 = need it")
    notes: str = ""  # free text: mood, constraints, stops ("coffee on the way")


def _scale(score: int, at_1: float, at_5: float) -> float:
    """Linear map of a 1-5 survey score onto [at_1, at_5]."""
    return round(at_1 + (score - 1) / 4 * (at_5 - at_1), 2)


class NamedStop(BaseModel):
    query: str  # something places.resolve can look up
    reason: str


class ProfileTweaks(BaseModel):
    """What the model may change based on the free-text notes. Returned as structured output."""

    protected_lane_weight: float | None = Field(None, ge=0, le=1)
    hill_weight: float | None = Field(None, ge=0, le=1)
    scenery_weight: float | None = Field(None, ge=0, le=1)
    stops: list[NamedStop] = []
    explanation: str = ""  # shown to the rider: what was changed and why


class RiderProfile(BaseModel):
    """Everything the planner, critic, and scorer read about the rider."""

    max_uphill_pct: float  # descents have no limit: a bike can brake
    protected_lane_weight: float = Field(0.8, ge=0, le=1)
    hill_weight: float = Field(0.5, ge=0, le=1)  # 1 = avoid hills hard, 0 = ignore them
    scenery_weight: float = Field(0.5, ge=0, le=1)  # TODO: not used by routing or scoring yet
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
    """Deterministic part: fixed answers to parameters. TODO: calibrate the ranges.

    elevation -> grade limits and how hard to avoid hills
    speed     -> how much longer than the shortest route a safer one may be, and how much protected
                 lanes are favored over directness
    scenery   -> scenery_weight
    """
    from grade import ELEVATION_LIMITS

    return RiderProfile(
        **ELEVATION_LIMITS[answers.elevation],
        hill_weight=_scale(answers.elevation, 1.0, 0.0),
        max_detour_ratio=_scale(answers.speed, 1.5, 1.05),
        protected_lane_weight=_scale(answers.speed, 0.9, 0.6),
        scenery_weight=_scale(answers.scenery, 0.0, 1.0),
        use_bike_share=answers.use_bike_share,
    )


def apply_tweaks(profile: RiderProfile, tweaks: ProfileTweaks) -> RiderProfile:
    """Merge the model's structured tweaks into the profile. TODO: call the model to get tweaks."""
    update = {k: v for k, v in tweaks.model_dump(exclude={"explanation"}).items() if v not in (None, [])}
    return profile.model_copy(update=update)
