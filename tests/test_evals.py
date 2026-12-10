"""Offline tests for the eval: the shared scorer and the Google baseline parser (no network)."""

import sys
from pathlib import Path

import polyline
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evals"))

import baselines  # noqa: E402
import score  # noqa: E402
from test_tools import fake_route, fakes  # noqa: E402,F401  (fixture: synthetic route due north, fake elevation)


@pytest.fixture(autouse=True)
def no_data_files(monkeypatch):
    monkeypatch.setattr(score.scenery, "load", lambda: (None, None))
    monkeypatch.setattr(score.bridges, "crossings", lambda pts: [])


def test_a_flat_route_meets_any_limit(fakes):
    m = score.score_steps(fake_route([(500, 0)])["steps"], limit=3)
    assert m["meets_limit"] and m["long_climbs_over_limit"] == 0
    assert m["steepest_climb_pct"] == 0.0 and m["climb_m"] == 0.0
    assert m["miles"] == pytest.approx(500 / 1609.34, abs=0.02)  # the fake route's points stop at 490 m


def test_a_long_climb_fails_a_low_limit_but_not_a_high_one(fakes):
    fakes["segments"] = [(200, 0), (150, 6), (200, 0)]  # 9 m up at 6%: too long to walk
    steps = fake_route(fakes["segments"])["steps"]
    low, high = score.score_steps(steps, limit=3), score.score_steps(steps, limit=7)
    assert not low["meets_limit"] and low["long_climbs_over_limit"] == 1
    assert high["meets_limit"]
    assert low["steepest_climb_pct"] == high["steepest_climb_pct"] == pytest.approx(6, abs=0.3)  # same measure
    assert low["climb_m"] == pytest.approx(9, abs=1)


def test_an_overpass_spike_adds_no_climbing(fakes):
    # 20 m up at 30% and back down: an overpass in the elevation data, not 6 m of climbing.
    fakes["segments"] = [(200, 0), (20, 30), (20, -30), (200, 0)]
    m = score.score_steps(fake_route(fakes["segments"])["steps"], limit=7)
    assert m["climb_m"] < 1 and m["meets_limit"]


def test_google_response_becomes_steps():
    line = [(40.80, -73.96), (40.81, -73.96), (40.81, -73.95)]
    data = {"routes": [{"distanceMeters": 1900, "duration": "480s", "legs": [{"steps": [
        {"polyline": {"encodedPolyline": polyline.encode(line[:2], 5)}, "distanceMeters": 1100,
         "navigationInstruction": {"instructions": "Head north on Amsterdam Ave toward W 112th St"}},
        {"polyline": {"encodedPolyline": polyline.encode(line[1:], 5)}, "distanceMeters": 800,
         "navigationInstruction": {"instructions": "Turn right onto W 116th St\nPass by a church"}},
    ]}]}]}
    r = baselines.parse_google(data)
    assert r["distance_m"] == 1900 and r["duration_s"] == 480
    assert [s["street"] for s in r["steps"]] == ["Amsterdam Ave", "W 116th St"]
    assert r["steps"][1]["points"][-1] == pytest.approx(line[-1])


def test_google_with_no_route_is_reported_not_invented():
    with pytest.raises(baselines.BaselineUnavailable):
        baselines.parse_google({})


def test_google_without_a_key_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(baselines, "CACHE", tmp_path)
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    with pytest.raises(baselines.BaselineUnavailable, match="GOOGLE_MAPS_API_KEY"):
        baselines.google("t99", {"lat": 40.8, "lng": -73.9}, {"lat": 40.7, "lng": -73.9})


def test_app_serves_the_eval_report(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    from fastapi.testclient import TestClient
    import app
    client = TestClient(app.app)
    monkeypatch.setattr(app, "EVAL_REPORT", tmp_path / "missing.html")
    assert client.get("/evals").status_code == 404
    page = tmp_path / "report.html"
    page.write_text("<h1>NYC Bike Router: eval results</h1>")
    monkeypatch.setattr(app, "EVAL_REPORT", page)
    res = client.get("/evals")
    assert res.status_code == 200 and "eval results" in res.text


def test_overlap_is_the_share_of_a_route_on_another():
    north = [(40.80 + i * 0.0001, -73.96) for i in range(100)]  # about 1.1 km due north
    beside = [(lat, lng + 0.0001) for lat, lng in north]  # 8 m east: the same street
    half = north[:50] + [(lat, -73.95) for lat, _ in north[50:]]  # second half 840 m east
    assert score.overlap(north, beside) == 1.0
    assert score.overlap(half, north) == pytest.approx(0.5, abs=0.02)
    assert score.overlap(north, [(40.70, -73.90), (40.71, -73.90)]) == 0.0


def test_token_use_is_counted_by_agent_only_when_a_tally_is_set():
    from types import SimpleNamespace

    from agents.usage import Usage
    from route_agents import planner

    def run(name, inp, out):
        return SimpleNamespace(last_agent=SimpleNamespace(name=name),
                               context_wrapper=SimpleNamespace(usage=Usage(requests=1, input_tokens=inp, output_tokens=out)))

    planner.count_tokens(run("Planner", 10, 5))  # no tally: nothing happens
    tally = planner.TOKENS.set({})
    try:
        planner.count_tokens(run("Planner", 1000, 200))
        planner.count_tokens(run("Planner", 1500, 100))
        planner.count_tokens(run("Critic", 800, 50))
        got = planner.TOKENS.get()
    finally:
        planner.TOKENS.reset(tally)
    assert got["Planner"] == {"calls": 2, "input": 2500, "cached_input": 0, "output": 300, "thinking": 0}
    assert got["Critic"]["input"] == 800 and planner.TOKENS.get() is None


def test_a_climb_counts_as_found_when_the_other_model_has_one_nearby():
    from types import SimpleNamespace

    import run_evals

    def climb(start, end):
        return SimpleNamespace(start_m=start, end_m=end)

    lidar = [climb(1000, 1100), climb(3000, 3080)]
    usgs = [climb(1130, 1220)]  # the same hill, placed 30 m later
    assert run_evals._missed(lidar, usgs) == [lidar[1]]
    assert run_evals._missed(usgs, lidar) == []


def test_a_chat_whose_history_was_lost_gets_the_trip_back(monkeypatch, tmp_path):
    """After a restart the page still has its session id, but the server has no history for it."""
    import asyncio

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    import app
    monkeypatch.setattr(app, "SESSIONS_DB", str(tmp_path / "sessions.db"))
    seen = []

    async def fake_loop(agent, message, session, hooks, profile, emit=None):
        seen.append(message)
        return "ok", []
    monkeypatch.setattr(app.critic, "plan_with_review", fake_loop)

    lost = app.ChatRequest(message="the other routes aren't showing", session_id="old-session",
                           trip="Columbus Circle to Chelsea Piers")
    asyncio.run(app.run_chat(lost, app.RecordToolCalls()))
    first = app.ChatRequest(message="Plan a bike route from A to B.", trip="A to B")  # a new chat: no note
    asyncio.run(app.run_chat(first, app.RecordToolCalls()))
    assert "restarted" in seen[0] and "Columbus Circle to Chelsea Piers" in seen[0] and seen[0].endswith("showing")
    assert seen[1] == "Plan a bike route from A to B."
