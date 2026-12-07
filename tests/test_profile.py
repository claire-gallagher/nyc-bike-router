"""The survey profile end to end, offline: tweak rules, planner instructions, tool fallbacks, /profile."""

import json

import pytest

import rider_profile as rp
import stadia
import tools
from route_agents import planner


def profile(**answers):
    return rp.from_survey(rp.SurveyAnswers(**answers))


def test_notes_can_only_make_the_climb_limit_stricter():
    p = profile(elevation=3)  # 7%
    assert rp.apply_tweaks(p, rp.ProfileTweaks(max_uphill_pct=4)).max_uphill_pct == 4
    assert rp.apply_tweaks(p, rp.ProfileTweaks(max_uphill_pct=12)).max_uphill_pct == 7


def test_tweaks_leave_unset_fields_alone_and_add_stops():
    p = profile(speed=5)
    stop = rp.NamedStop(query="coffee shop", reason="needs coffee", where="start")
    out = rp.apply_tweaks(p, rp.ProfileTweaks(scenery_weight=0.9, stops=[stop], explanation="Added coffee."))
    assert out.scenery_weight == 0.9 and out.stops == [stop]
    assert (out.protected_lane_weight, out.max_detour_ratio) == (p.protected_lane_weight, p.max_detour_ratio)


def test_planner_instructions_carry_the_profile():
    class Ctx:
        context = profile(elevation=1, use_bike_share=False)

    text = planner.instructions(Ctx(), None)
    assert "at most 3%" in text and "their own bike" in text

    class NoSurvey:
        context = None

    assert "has not filled in the survey" in planner.instructions(NoSurvey(), None)


@pytest.fixture
def captured(monkeypatch):
    """Fake places, routing and grading; capture what plan_bike_route sends to routing."""
    from test_tools import START, fake_route, north  # noqa: F401  (reuse the synthetic route)
    import grade
    from grade import haversine_m

    calls = {}
    monkeypatch.setattr(tools.places, "resolve", lambda p: {"name": p, "lat": START[0], "lng": START[1]})
    monkeypatch.setattr(stadia, "compute_bike_routes",
                        lambda stops, **kw: calls.update(kw=kw, stops=[s["name"] for s in stops]) or [fake_route([(500, 0)])])
    real = grade.analyze_route
    monkeypatch.setattr(grade, "analyze_route", lambda steps, elevation_fn=None: real(steps, lambda pts: [50.0] * len(pts)))
    monkeypatch.setattr(tools.bike_lanes, "load", lambda: None)
    monkeypatch.setattr(tools.scenery, "load", lambda: (None, None))  # never the real data files
    monkeypatch.setattr(tools.bridges, "crossings", lambda pts: [])
    return calls


def test_tools_use_the_survey_profile_when_the_model_leaves_it_out(captured):
    p = profile(elevation=1, speed=1, use_bike_share=False)
    token = tools.PROFILE.set(p)
    try:
        out = json.loads(tools.plan_bike_route("A", "B"))
    finally:
        tools.PROFILE.reset(token)
    assert out["limits"] == {"max_uphill_pct": 3}
    assert captured["kw"]["use_hills"] == 0.0 and captured["kw"]["use_roads"] == round(1 - p.protected_lane_weight, 2)
    assert "bike_share" not in out


def test_model_can_override_the_profile_when_the_rider_asks(captured):
    token = tools.PROFILE.set(profile(elevation=1, use_bike_share=False))
    try:
        out = json.loads(tools.plan_bike_route("A", "B", max_uphill_pct=9))
    finally:
        tools.PROFILE.reset(token)
    assert out["limits"] == {"max_uphill_pct": 9}


def test_no_profile_uses_a_cautious_default(captured):
    assert json.loads(tools.plan_bike_route("A", "B"))["limits"] == {"max_uphill_pct": tools.DEFAULT_MAX_UPHILL_PCT}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")  # building the agents must not need gcloud
    from fastapi.testclient import TestClient
    import app
    return TestClient(app.app), app


def test_profile_endpoint_without_notes_needs_no_model(client, monkeypatch):
    c, app = client

    async def boom(notes):
        raise AssertionError("no model call expected")

    monkeypatch.setattr(app.profile_reader, "read_notes", boom)
    body = c.post("/profile", json={"elevation": 2, "speed": 3, "scenery": 3, "use_bike_share": True}).json()
    assert body["profile"]["max_uphill_pct"] == 5 and body["tweaks"] is None


def test_profile_endpoint_applies_the_models_tweaks(client, monkeypatch):
    c, app = client

    async def fake(notes):
        return rp.ProfileTweaks(max_uphill_pct=3, stops=[rp.NamedStop(query="coffee", reason="coffee", where="start")],
                                explanation="Kept it flat and added coffee.")

    monkeypatch.setattr(app.profile_reader, "read_notes", fake)
    body = c.post("/profile", json={"elevation": 4, "notes": "sore knee, coffee first"}).json()
    assert body["profile"]["max_uphill_pct"] == 3
    assert body["profile"]["stops"][0]["query"] == "coffee"
    assert body["tweaks"]["explanation"] == "Kept it flat and added coffee."


def test_profile_endpoint_survives_a_model_failure(client, monkeypatch):
    c, app = client

    async def fail(notes):
        raise RuntimeError("model down")

    monkeypatch.setattr(app.profile_reader, "read_notes", fail)
    body = c.post("/profile", json={"elevation": 3, "notes": "anything"}).json()
    assert body["profile"]["max_uphill_pct"] == 7 and "model down" in body["notes_error"]
