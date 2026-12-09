"""The rider survey and the structured profile it turns into.

Fixed survey questions map straight to routing and scoring parameters with no model call
(from_survey). The one free-text question ("notes") goes to the model, which must return a
schema-checked ProfileTweaks object (structured output, route_agents/profile_reader.py), not prose.
apply_tweaks merges it under rules enforced here: notes can make the climb limit stricter, never looser.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Score = Annotated[int, Field(ge=1, le=5)]  # every survey scale runs 1-5; 3 is neutral


class SurveyAnswers(BaseModel):
    """What the rider fills in before planning: three 1-5 scores plus free-text notes."""

    region: Literal["nyc"] = "nyc"  # other regions show as "coming soon" in the UI
    use_bike_share: bool = True  # Citi Bike (ends at a dock with open slots, then a walk) or own bike
    destination: str | None = None
    elevation: Score = Field(3, description="how hilly the ride may be: 1 = flat, 5 = bring it on")
    speed: Score = Field(3, description="how much the fastest route matters: 1 = all day, 5 = running late")
    scenery: Score = Field(3, description="trees, parks, side streets away from arterials: 1 = don't care, 5 = need it")
    notes: str = ""  # free text: mood, constraints, stops ("coffee on the way")


def _scale(score: int, at_1: float, at_5: float) -> float:
    """Linear map of a 1-5 survey score onto [at_1, at_5]."""
    return round(at_1 + (score - 1) / 4 * (at_5 - at_1), 2)


class NamedStop(BaseModel):
    query: str = Field(description="what to look up, e.g. 'coffee shop' or 'Whole Foods Union Square'")
    reason: str = Field(description="why the rider wants it, in their words")
    where: Literal["start", "middle", "end", "anywhere"] = Field(
        "anywhere", description="where along the ride the rider wants the stop")


class ProfileTweaks(BaseModel):
    """What the model may change based on the free-text notes. Returned as structured output.

    Every field is optional: leave a field null (or the list empty) when the notes don't ask for it.
    """

    max_uphill_pct: float | None = Field(
        None, ge=2, le=12, description="a stricter climb limit in percent, only if the notes ask for flatter "
                                       "(tired legs, sore knee, heavy load); never to allow steeper climbs")
    protected_lane_weight: float | None = Field(
        None, ge=0, le=1, description="0-1: how strongly to prefer protected bike lanes (1 = strongly)")
    hill_weight: float | None = Field(None, ge=0, le=1, description="0-1: how strongly to avoid hills (1 = strongly)")
    scenery_weight: float | None = Field(
        None, ge=0, le=1, description="0-1: how much the rider wants parks, trees, quiet streets")
    stops: list[NamedStop] = Field([], description="places the rider wants to stop on the way")
    explanation: str = Field("", description="one or two sentences to the rider: what was changed and why")


class RiderProfile(BaseModel):
    """Everything the planner, critic, and scorer read about the rider."""

    max_uphill_pct: float  # descents have no limit: a bike can brake
    protected_lane_weight: float = Field(0.8, ge=0, le=1)
    hill_weight: float = Field(0.5, ge=0, le=1)  # 1 = avoid hills hard, 0 = ignore them
    scenery_weight: float = Field(0.5, ge=0, le=1)  # above 0.5, greener routes rank higher (tools.scenery_bonus)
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
    """Merge the model's structured tweaks into the profile.

    Enforced here, not trusted to the model: the climb limit can only go down.
    """
    update = {k: v for k, v in tweaks.model_dump(exclude={"explanation", "stops"}).items() if v is not None}
    if "max_uphill_pct" in update:
        update["max_uphill_pct"] = min(update["max_uphill_pct"], profile.max_uphill_pct)
    if tweaks.stops:
        update["stops"] = [*profile.stops, *tweaks.stops]
    return profile.model_copy(update=update)


def describe(profile: RiderProfile) -> str:
    """The profile in plain words, for the planner's instructions."""
    lines = [
        f"- Climbs: at most {profile.max_uphill_pct:g}% (pass max_uphill_pct={profile.max_uphill_pct:g}). "
        "Only climbs over the limit for more than about 100 m fail a route; shorter steep pitches can be pushed "
        "through or walked. Descents never count against a route.",
        f"- Bike: {'Citi Bike (pass use_bike_share=true): the ride ends at a dock with open slots, then a walk'
                    if profile.use_bike_share else 'their own bike (use_bike_share=false)'}.",
        f"- Protected bike lanes: weight {profile.protected_lane_weight:.2f} of 1. A safer route may be up to "
        f"{profile.max_detour_ratio:.2f}x the length of the shortest one.",
        f"- Scenery (street trees, parks, greenways): weight {profile.scenery_weight:.2f} of 1. "
        + ("The rider wants a green ride: say what the route offers (trees per 100 m, parks, greenways), "
           "and when a park or greenway is close by, try a waypoint through it."
           if profile.scenery_weight > 0.5 else "Not a priority: mention scenery only if it stands out."),
    ]
    for s in profile.stops:
        lines.append(f"- Wants a stop: {s.query} ({s.reason}; {s.where} of the ride).")
    return "\n".join(lines)
