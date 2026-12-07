"""Critic agent: checks each candidate route against the rider profile and returns a structured
verdict the planner must act on. STUB.

Deterministic checks (grade limits, protected share, wrong-way one-way lanes, detour ratio) run in
code first; the model judges what code can't and explains the verdict. Its output is schema-checked
(CriticVerdict), not prose.
"""

from typing import Literal

from pydantic import BaseModel

MAX_ROUNDS = 3  # planner/critic round trips before reporting the best compromise


class Issue(BaseModel):
    kind: Literal["grade", "lane", "direction", "detour", "dock", "other"]
    where: str  # street and cross streets, or mile marker
    detail: str


class CriticVerdict(BaseModel):
    route_id: str
    accept: bool
    issues: list[Issue] = []
    suggestion: str = ""  # what the planner should try next, e.g. a waypoint on a parallel street


def check(route_id: str, profile) -> CriticVerdict:
    """Run the deterministic checks, then the model, for one planned route. TODO."""
    raise NotImplementedError
