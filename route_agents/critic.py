"""Critic: reviews the planner's recommended route and reply, and sends them back until they fit the rider.

Generator/critic loop (plan_with_review), at most MAX_ROUNDS planner runs per rider message:

  1. The planner plans with its tools and answers with a PlannerAnswer: the route_id it recommends
     and its reply to the rider (structured output).
  2. check_route() runs the deterministic checks in code on that route's server-side record
     (tools.ROUTES) against the rider's profile: climbs sustained over the limit for ~100 m,
     a missing Citi Bike end dock, requested stops with no waypoint. These are facts, not opinions.
  3. The critic model reads the route facts and the draft reply and returns a CriticVerdict
     (structured output): what the reply gets wrong or leaves out, and a concrete suggestion.
  4. Code merges the two. The model can add problems but cannot accept a route that code rejected.
     If anything must be fixed, the verdict goes back to the planner as the next message.

Some climbs can't be avoided (Morningside Heights and Grand Army Plaza both sit on ridges). If the
planner has had a round to steer around the climbs and the route still has as many, they are
treated as unavoidable: still required in the reply, but no longer grounds to send it back.

The loop stops when the verdict accepts, after MAX_ROUNDS, or when a round fixes nothing (fewer
must-fix issues is progress; the same or more is not). Anything still wrong in the answer the rider
gets is listed under it, never dropped.

For a rider who asked for scenery, a clearly greener route from the same call that is as safe is a
must-fix. Detour length isn't checked here: plan_bike_route already drops routes longer than the
profile's max_detour_ratio allows.
"""

import asyncio
import json
import time
from typing import Awaitable, Callable, Literal

from agents import Agent, AgentOutputSchema, ModelSettings, Runner
from agents.exceptions import MaxTurnsExceeded
from agents.extensions.models.litellm_model import LitellmModel
from pydantic import BaseModel, Field

import bike_lanes
import grade
import rider_profile
import tools
from route_agents.planner import MODEL, REASONING, PlannerAnswer, count_tokens, vertex_project

MAX_ROUNDS = 3  # planner runs per rider message, the first included
MAX_TURNS_PER_ROUND = 12  # model turns in the first planner run; keeps it from spiraling into re-plans
REVISION_TURNS = 8  # model turns in a revision round: fix what the critic listed, not start over
TIME_BUDGET_S = 150  # the whole answer, all rounds; graders wait at most 5 minutes per task
MIN_ROUND_S = 30  # don't start a revision round with less time than this left
NO_LANE_NOTE = 0.25  # mention it when more than this share of the ride has no bike lane
GREENER_BY = 0.1  # a route planned alongside is "clearly greener" when its scenery index is this much higher
SAFE_ENOUGH = 0.1  # ...and its protected-lane share is at most this much lower


class Issue(BaseModel):
    kind: Literal["grade", "lane", "dock", "stop", "scenery", "data", "reply", "other"]
    severity: Literal["must_fix", "mention"] = Field(
        description="must_fix: the planner has to change the route or the reply. mention: fine to keep, "
                    "but the reply must tell the rider")
    where: str = Field(description="street and cross streets, a mile marker, or 'reply'")
    detail: str


class CriticVerdict(BaseModel):
    route_id: str
    accept: bool
    issues: list[Issue] = []
    suggestion: str = Field("", description="what the planner should try next, e.g. a waypoint on a parallel street")


class ModelReview(BaseModel):
    """What the critic model returns: only the problems it finds in the reply, and a suggestion."""

    reply_issues: list[Issue] = Field([], description="problems with the draft reply; kind 'reply'")
    suggestion: str = Field("", description="one concrete next step for the planner, or empty if none")


# --- Deterministic checks -------------------------------------------------------------------------


def check_route(route_id: str | None, profile: rider_profile.RiderProfile | None) -> tuple[list[Issue], dict]:
    """Code checks of one planned route against the profile: (issues, facts for the critic model)."""
    record = tools.ROUTES.get(route_id) if route_id else None
    if record is None:
        return [Issue(kind="reply", severity="must_fix", where="reply",
                      detail=f"route_id {route_id!r} is not a route planned in this conversation. "
                             "Recommend a route_id that plan_bike_route returned.")], {}

    a, tiers = record["analysis"], record["tiers"]
    limit = record["limits"]["max_uphill_pct"]
    issues: list[Issue] = []
    if profile and limit > profile.max_uphill_pct:
        issues.append(Issue(kind="grade", severity="mention", where="whole route",
                            detail=f"Planned with a {limit:g}% climb limit, looser than the survey's "
                                   f"{profile.max_uphill_pct:g}%. Fine only if the rider asked for it."))

    climbs = [s for s in grade.find_stretches(a, limit) if not s.possible_artifact]
    short = [s for s in climbs if grade.is_walkable_climb(s)]
    for s in climbs:
        if s in short:
            continue
        between = " and ".join(n for n in (s.prev_street, s.next_street) if n)
        where = f"{s.street}" + (f" between {between}" if between else "") + f" (mile {tools._miles(s.start_m)})"
        issues.append(Issue(kind="grade", severity="must_fix", where=where,
                            detail=f"{round(s.length_m)} m climb, {s.max_grade_pct}% at its steepest and "
                                   f"{s.ride_grade_pct}% sustained over 100 m: over the {limit:g}% limit"))
    if short:  # one line for the rider, not one per block
        steepest = max(short, key=lambda s: s.max_grade_pct)
        issues.append(Issue(kind="grade", severity="mention", where="short climbs",
                            detail=f"{len(short)} short steep pitch(es) over the limit, none sustained for 100 m; the "
                                   f"steepest is {steepest.max_grade_pct}% on {steepest.street}."))

    shares = bike_lanes.shares(tiers, a.dist_m)
    if shares.get("none", 0) > NO_LANE_NOTE:
        issues.append(Issue(kind="lane", severity="mention", where="whole route",
                            detail=f"{shares['none']:.0%} of the ride has no bike lane."))

    share_info = record.get("bike_share")
    if profile and profile.use_bike_share and not record.get("docks"):
        issues.append(Issue(kind="dock", severity="must_fix", where="end of ride",
                            detail="The rider is on Citi Bike but this route has no end dock. "
                                   "Re-plan with use_bike_share=true."))
    elif share_info and share_info.get("warning"):
        issues.append(Issue(kind="dock", severity="mention", where="end of ride", detail=share_info["warning"]))

    wanted = profile.stops if profile else []
    waypoints = len(record["stops"]) - 2
    if len(wanted) > waypoints:
        missing = ", ".join(f"{s.query} ({s.where})" for s in wanted[waypoints:])
        issues.append(Issue(kind="stop", severity="must_fix", where="route stops",
                            detail=f"The rider asked for stops this route doesn't make: {missing}. Use find_place "
                                   "for a real place near the route and re-plan with it as a waypoint."))

    issues += _greener_alternative(route_id, record, profile)

    gaps = grade.data_gaps(a)
    for g in gaps:
        issues.append(Issue(kind="data", severity="mention", where=f"{g['streets'][0]} (mile {tools._miles(g['start_m'])})",
                            detail="No elevation data here; the grade is unknown."))

    # The facts are what the planner's tools told it about this route, so the reply is checked
    # against the same numbers: the route summary, the climbs as get_grade_details lists them, docks.
    facts = {
        **record.get("summary", {}),
        "places": [p["name"] for p in record["stops"]],
        "climb_limit_pct": limit,
        "climbs_over_limit": [tools._stretch_summary(s, tiers, a.dist_m) for s in climbs],
        "bike_share": share_info,
    }
    return issues, facts


def _greener_alternative(route_id: str, record: dict, profile) -> list[Issue]:
    """For a rider who asked for scenery: a route from the same plan_bike_route call that is clearly
    greener, just as safe, and no worse on the climb limit."""
    if not profile or tools.scenery_bonus(profile) == 0 or "index" not in record.get("summary", {}).get("scenery", {}):
        return []
    mine = record["summary"]

    def climbs(s):
        return s["stretches_over_limits"]["uphill_too_long_to_walk"]

    def protected(s):
        return s["bike_facilities"].get("protected", 0)

    better = [(rid, r["summary"]) for rid, r in list(tools.ROUTES.items())
              if rid != route_id and r.get("batch") == record.get("batch") and "summary" in r
              and r["summary"]["scenery"].get("index", 0) >= mine["scenery"]["index"] + GREENER_BY
              and climbs(r["summary"]) <= climbs(mine) and protected(r["summary"]) >= protected(mine) - SAFE_ENOUGH]
    if not better:
        return []
    rid, s = max(better, key=lambda b: b[1]["scenery"]["index"])
    return [Issue(kind="scenery", severity="must_fix", where="route choice",
                  detail=f"The rider asked for a green ride, and route {rid} ({s['description']}) is greener "
                         f"(scenery index {s['scenery']['index']} vs {mine['scenery']['index']}) with as few long "
                         f"climbs and {protected(s):.0%} protected lanes. Recommend it instead.")]


# --- Critic model ---------------------------------------------------------------------------------

INSTRUCTIONS = """
You review a bike route planner's answer to a new New York City rider before the rider sees it.
You get the rider's request, their survey profile, facts about the recommended route computed by
code (trust them; they are measured), issues code already found, and the planner's draft reply.

Find real problems with the draft reply only, as reply_issues of kind "reply" and severity "must_fix":
- A number that is wrong, not just rounded: ignore differences under 0.5 percentage points, 0.1
  mile, 2 minutes, or a few meters.
- A must_fix or mention issue from code, a bridge whose grade is estimated, or (on Citi Bike) the
  end dock and a backup, that the reply leaves out. Short steep pitches may be summed up in one line.
- A bike lane, place, grade, or dock stated as fact that neither the facts nor the rider support.
- Something the rider asked for that the reply ignores. If the profile says the rider wants a green
  ride, the reply must say what scenery the route has (from facts.scenery).
Don't list the code's issues again; they are added for you. Don't flag tone, length, or wording.
Most good replies have no issues: return an empty list when nothing is actually wrong.

suggestion: one concrete next step for the planner, route problems first. For a climb that must be
fixed, name a parallel street or waypoint near it (from streets_in_order or nearby streets you know
are flatter). Leave it empty if there is nothing to fix.
""".strip()


def build_critic() -> Agent:
    return Agent(
        name="Critic",
        instructions=INSTRUCTIONS,
        model=LitellmModel(model=MODEL, api_key="unused"),
        model_settings=ModelSettings(reasoning=REASONING,
                                     extra_args={"vertex_location": "global", "vertex_project": vertex_project()}),
        output_type=AgentOutputSchema(ModelReview, strict_json_schema=False),
    )


async def judge(request: str, profile, facts: dict, code_issues: list[Issue], reply: str) -> ModelReview:
    """The critic model's review of the draft reply. One call, structured output."""
    prompt = "\n\n".join([
        f"Rider's request:\n{request}",
        "Rider's survey profile:\n" + (rider_profile.describe(profile) if profile else "(no survey)"),
        "Route facts (from code):\n" + json.dumps(facts, indent=1),
        "Issues code found:\n" + (json.dumps([i.model_dump() for i in code_issues], indent=1) if code_issues else "none"),
        f"Planner's draft reply:\n{reply}",
    ])
    result = await Runner.run(build_critic(), prompt, max_turns=1)
    count_tokens(result)
    return result.final_output


async def check(answer: PlannerAnswer, request: str, profile) -> CriticVerdict:
    """Code checks plus the critic model, merged. Code's must-fix issues can't be overruled."""
    issues, facts = check_route(answer.route_id, profile)
    suggestion = ""
    if facts:  # a real route: have the model review the reply against it
        try:
            review = await judge(request, profile, facts, issues, answer.reply)
            issues += [i.model_copy(update={"kind": "reply"}) for i in review.reply_issues]
            suggestion = review.suggestion
        except Exception as e:  # the code checks still stand without the model
            suggestion = f"(The critic model couldn't review the reply: {type(e).__name__}.)"
    accept = not any(i.severity == "must_fix" for i in issues)
    return CriticVerdict(route_id=answer.route_id or "", accept=accept, issues=issues, suggestion=suggestion)


# --- The loop -------------------------------------------------------------------------------------


def must_fix(verdict: CriticVerdict) -> list[Issue]:
    return [i for i in verdict.issues if i.severity == "must_fix"]


def climbs_to_fix(verdict: CriticVerdict) -> int:
    return sum(i.kind == "grade" and i.severity == "must_fix" for i in verdict.issues)


def accept_unavoidable_climbs(verdict: CriticVerdict) -> CriticVerdict:
    """The planner already had a round to steer around these climbs: keep them for the reply, but as
    things to tell the rider, not reasons to send the answer back again."""
    issues = [i.model_copy(update={"severity": "mention", "detail": f"Unavoidable after re-planning: {i.detail}"})
              if i.kind == "grade" and i.severity == "must_fix" else i for i in verdict.issues]
    return verdict.model_copy(update={"issues": issues,
                                      "accept": not any(i.severity == "must_fix" for i in issues)})


def feedback(verdict: CriticVerdict, round_no: int) -> str:
    """The critic's verdict as the planner's next message."""
    lines = [f"[Route reviewer, not the rider. Round {round_no} of {MAX_ROUNDS}.] Your answer recommending "
             f"route {verdict.route_id} was sent back. Must fix:"]
    lines += [f"- {i.kind} at {i.where}: {i.detail}" for i in must_fix(verdict)]
    mentions = [i for i in verdict.issues if i.severity == "mention"]
    if mentions:
        lines.append("The reply must also tell the rider:")
        lines += [f"- {i.where}: {i.detail}" for i in mentions]
    if verdict.suggestion:
        lines.append(f"Suggestion: {verdict.suggestion}")
    lines.append("Re-plan if a route problem can be fixed, otherwise say plainly in the reply why it can't. "
                 "Then answer again in the same format, written to the rider.")
    return "\n".join(lines)


def with_open_issues(reply: str, verdict: CriticVerdict) -> str:
    """The reply the rider gets when the loop ends without an accepted answer: nothing is hidden."""
    left = must_fix(verdict)
    if not left:
        return reply
    # Climbs are summed up: the reply lists them (the critic flags it if one is missing). Anything
    # else, such as a wrong number in the reply or a missing stop, is listed in full.
    climbs = [i for i in left if i.kind == "grade"]
    notes = [f"- {i.where}: {i.detail}" for i in left if i.kind != "grade"]
    if climbs:
        notes.insert(0, f"- {len(climbs)} climb(s) stay over your limit for more than 100 m, and no flatter route "
                        "was found. Walk your bike or take it slow there.")
    return (f"{reply}\n\n**Route reviewer:** this is the best route found, but it still has problems:\n"
            + "\n".join(notes))


Emit = Callable[[dict], Awaitable[None]]


async def run_planner(planner: Agent, message: str, session, hooks, profile,
                      max_turns: int = MAX_TURNS_PER_ROUND) -> PlannerAnswer:
    """One planner round. Split out so tests can fake it."""
    result = await Runner.run(planner, message, session=session, hooks=hooks, max_turns=max_turns, context=profile)
    count_tokens(result)
    return result.final_output


async def plan_with_review(planner: Agent, message: str, session, hooks, profile,
                           emit: Emit | None = None) -> tuple[str, list[CriticVerdict]]:
    """Run the planner, then the critic, up to MAX_ROUNDS times. Returns (reply for the rider, verdicts).

    Revision rounds share TIME_BUDGET_S: one that runs past it is cut off and the best answer so far
    is returned, with its problems listed. The first round has no deadline (it is bounded by its
    turns), because without it there is nothing to return.
    """
    verdicts: list[CriticVerdict] = []
    best: tuple[int, PlannerAnswer, CriticVerdict] | None = None
    prompt = message
    deadline = time.monotonic() + TIME_BUDGET_S
    for round_no in range(1, MAX_ROUNDS + 1):
        try:
            if best is None:
                answer = await run_planner(planner, prompt, session, hooks, profile)
            else:
                answer = await asyncio.wait_for(
                    run_planner(planner, prompt, session, hooks, profile, max_turns=REVISION_TURNS),
                    timeout=max(deadline - time.monotonic(), 1))
        except (MaxTurnsExceeded, asyncio.TimeoutError):
            if best is None:
                raise
            break  # keep the best answer so far
        if not answer.route_id:  # no route to check: a question back to the rider, or an error to explain
            return answer.reply, verdicts
        verdict = await check(answer, message, profile)
        if verdicts and climbs_to_fix(verdict) and climbs_to_fix(verdict) >= climbs_to_fix(verdicts[-1]):
            verdict = accept_unavoidable_climbs(verdict)
        verdicts.append(verdict)
        if emit:
            await emit({"type": "review", "round": round_no,
                        "elapsed_s": round(time.monotonic() - deadline + TIME_BUDGET_S), **verdict.model_dump()})
        fixes = len(must_fix(verdict))
        if verdict.accept:
            return answer.reply, verdicts
        made_progress = best is None or fixes < best[0]
        if made_progress:
            best = (fixes, answer, verdict)
        if not made_progress or round_no == MAX_ROUNDS or deadline - time.monotonic() < MIN_ROUND_S:
            break
        prompt = feedback(verdict, round_no)
    _, answer, verdict = best
    return with_open_issues(answer.reply, verdict), verdicts
