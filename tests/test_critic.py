"""The critic and the planner/critic loop, offline: real code checks on synthetic routes, fake models."""

import asyncio
import json

import pytest

import rider_profile as rp
import tools
from route_agents import critic
from route_agents.planner import PlannerAnswer
from test_tools import fakes  # noqa: F401  (fixture: synthetic route, elevation set per test)


def profile(**kw):
    stops = kw.pop("stops", [])
    p = rp.from_survey(rp.SurveyAnswers(**{"use_bike_share": False, **kw}))
    return p.model_copy(update={"stops": stops})


def plan(p, *args, **kw):
    token = tools.PROFILE.set(p)
    try:
        return json.loads(tools.plan_bike_route("A", "B", *args, **kw))["routes"][0]["route_id"]
    finally:
        tools.PROFILE.reset(token)


def kinds(issues, severity):
    return [i.kind for i in issues if i.severity == severity]


# --- Code checks ---------------------------------------------------------------------------------


def test_long_climb_over_the_limit_must_be_fixed(fakes):
    fakes["segments"] = [(200, 0), (150, 8), (200, 0)]
    p = profile(elevation=1)
    issues, facts = critic.check_route(plan(p), p)
    assert kinds(issues, "must_fix") == ["grade"]
    assert facts["climbs_over_limit"][0]["walkable_climb"] is False


def test_short_climb_is_only_a_mention(fakes):
    fakes["segments"] = [(200, 0), (30, 7), (200, 0)]
    p = profile(elevation=1)
    issues, _ = critic.check_route(plan(p), p)
    assert kinds(issues, "must_fix") == [] and "grade" in kinds(issues, "mention")


def test_flat_route_with_nothing_asked_passes(fakes):
    p = profile(elevation=1)
    issues, facts = critic.check_route(plan(p), p)
    assert kinds(issues, "must_fix") == [] and facts["miles"] > 0


def test_requested_stop_without_a_waypoint_must_be_fixed(fakes):
    p = profile(stops=[rp.NamedStop(query="coffee", reason="coffee", where="start")])
    issues, _ = critic.check_route(plan(p), p)
    assert kinds(issues, "must_fix") == ["stop"]
    issues, _ = critic.check_route(plan(p, waypoints=["Joe Coffee"]), p)
    assert kinds(issues, "must_fix") == []


def test_citi_bike_rider_needs_an_end_dock(fakes):
    p = profile(use_bike_share=True)
    issues, _ = critic.check_route(plan(p, use_bike_share=False), p)
    assert kinds(issues, "must_fix") == ["dock"]


def test_unknown_route_id_must_be_fixed():
    issues, facts = critic.check_route("nope1234", profile())
    assert kinds(issues, "must_fix") == ["reply"] and facts == {}


# --- Code and model merged -----------------------------------------------------------------------


def test_model_cannot_accept_a_route_code_rejected(fakes, monkeypatch):
    fakes["segments"] = [(200, 0), (150, 8), (200, 0)]
    p = profile(elevation=1)

    async def happy(*a):
        return critic.ModelReview(reply_issues=[], suggestion="")

    monkeypatch.setattr(critic, "judge", happy)
    v = asyncio.run(critic.check(PlannerAnswer(route_id=plan(p), reply="Looks great!"), "A to B", p))
    assert v.accept is False and kinds(v.issues, "must_fix") == ["grade"]


def test_model_reply_issues_send_it_back(fakes, monkeypatch):
    p = profile()

    async def picky(*a):
        return critic.ModelReview(
            reply_issues=[critic.Issue(kind="other", severity="must_fix", where="reply", detail="says 5 miles; it's 0.3")],
            suggestion="Correct the distance.")

    monkeypatch.setattr(critic, "judge", picky)
    v = asyncio.run(critic.check(PlannerAnswer(route_id=plan(p), reply="5 miles"), "A to B", p))
    assert v.accept is False and kinds(v.issues, "must_fix") == ["reply"] and v.suggestion == "Correct the distance."


def test_critic_model_failure_keeps_the_code_verdict(fakes, monkeypatch):
    p = profile()

    async def down(*a):
        raise RuntimeError("model down")

    monkeypatch.setattr(critic, "judge", down)
    v = asyncio.run(critic.check(PlannerAnswer(route_id=plan(p), reply="ok"), "A to B", p))
    assert v.accept is True and "couldn't review" in v.suggestion


# --- The loop ------------------------------------------------------------------------------------


def issue(n, kind="reply"):
    return [critic.Issue(kind=kind, severity="must_fix", where=f"hill {k}", detail="too steep") for k in range(n)]


@pytest.fixture
def scripted(monkeypatch):
    """Planner answers and verdicts play back in order; records what the planner was sent."""
    state = {"answers": [], "fixes": [], "prompts": []}

    async def planner(agent, message, session, hooks, profile, max_turns=None):
        state["prompts"].append(message)
        if state.get("slow") and len(state["prompts"]) > 1:
            await asyncio.sleep(5)
        return state["answers"].pop(0)

    async def check(answer, request, profile):
        n = state["fixes"].pop(0)
        return critic.CriticVerdict(route_id=answer.route_id or "", accept=n == 0,
                                    issues=issue(n, state.get("kind", "reply")), suggestion="try Amsterdam Ave")

    monkeypatch.setattr(critic, "run_planner", planner)
    monkeypatch.setattr(critic, "check", check)
    return state


def run(state, answers, fixes):
    state["answers"] = [PlannerAnswer(route_id=f"r{k}", reply=text) for k, text in enumerate(answers)]
    state["fixes"] = fixes
    events = []

    async def emit(e):
        events.append(e)

    reply, verdicts = asyncio.run(critic.plan_with_review(None, "Columbia to Grand Army Plaza", None, None, None, emit))
    return reply, verdicts, events


def test_sent_back_once_then_accepted(scripted):
    reply, verdicts, events = run(scripted, ["first try", "second try"], [1, 0])
    assert reply == "second try"
    assert [v.accept for v in verdicts] == [False, True]
    assert [e["round"] for e in events] == [1, 2]
    feedback = scripted["prompts"][1]
    assert "Route reviewer" in feedback and "hill 0" in feedback and "try Amsterdam Ave" in feedback


def test_no_progress_stops_early_with_the_problems_listed(scripted):
    reply, verdicts, _ = run(scripted, ["first try", "second try", "third try"], [1, 2, 0])
    assert len(verdicts) == 2  # round 2 was worse, so round 3 never ran
    assert reply.startswith("first try") and "still has problems" in reply and "hill 0" in reply


def test_stops_after_max_rounds_with_the_best_answer(scripted):
    reply, verdicts, _ = run(scripted, ["a", "b", "c"], [3, 2, 1])
    assert len(verdicts) == critic.MAX_ROUNDS
    assert reply.startswith("c") and "still has problems" in reply


def test_a_question_to_the_rider_skips_the_critic(scripted):
    scripted["answers"] = [PlannerAnswer(route_id=None, reply="Where are you starting from?")]
    reply, verdicts = asyncio.run(critic.plan_with_review(None, "a route please", None, None, None))
    assert reply == "Where are you starting from?" and verdicts == []


def test_climbs_that_survive_a_replan_are_accepted_as_unavoidable(scripted):
    scripted["kind"] = "grade"
    reply, verdicts, _ = run(scripted, ["first try", "second try"], [2, 2])
    assert reply == "second try"  # no "still has problems": the climbs are disclosed, not hidden
    assert [v.accept for v in verdicts] == [False, True]
    assert all(i.severity == "mention" and i.detail.startswith("Unavoidable") for i in verdicts[1].issues)


def test_short_walkable_climbs_are_summed_up_in_one_mention(fakes):
    fakes["segments"] = [(200, 0), (30, 7), (100, 0), (30, 8), (200, 0)]
    p = profile(elevation=1)
    issues, facts = critic.check_route(plan(p), p)
    [m] = [i for i in issues if i.kind == "grade"]
    assert m.severity == "mention" and m.detail.startswith("2 short steep pitch")
    assert len(facts["climbs_over_limit"]) == 2 and "miles" in facts  # the tool's own summary


def test_a_revision_past_the_time_budget_is_cut_off(scripted, monkeypatch):
    monkeypatch.setattr(critic, "TIME_BUDGET_S", 0.2)
    monkeypatch.setattr(critic, "MIN_ROUND_S", 0)
    scripted["slow"] = True
    reply, verdicts, _ = run(scripted, ["first try", "second try"], [1, 0])
    assert len(verdicts) == 1 and reply.startswith("first try") and "still has problems" in reply


def test_no_revision_starts_without_time_for_one(scripted, monkeypatch):
    monkeypatch.setattr(critic, "MIN_ROUND_S", critic.TIME_BUDGET_S + 1)
    reply, verdicts, _ = run(scripted, ["first try", "second try"], [1, 0])
    assert len(verdicts) == 1 and len(scripted["prompts"]) == 1


def test_open_climbs_are_summed_up_and_other_problems_listed():
    v = critic.CriticVerdict(route_id="r1", accept=False, issues=[
        *issue(2, "grade"),
        critic.Issue(kind="reply", severity="must_fix", where="reply", detail="says 5 miles; it's 3"),
        critic.Issue(kind="grade", severity="mention", where="short climbs", detail="3 short climbs"),
    ])
    out = critic.with_open_issues("Here's your route.", v)
    assert "2 climb(s) stay over your limit" in out and "says 5 miles" in out
    assert "hill 0" not in out and "3 short climbs" not in out
