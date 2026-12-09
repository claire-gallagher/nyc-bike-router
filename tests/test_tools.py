"""Offline tests for tools.py: fake routing, places, and elevation; real grading and summaries."""

import json

import pytest

import grade
import places
import stadia
import tools
from grade import haversine_m

START = (40.78, -73.97)
M_PER_DEG = haversine_m((0, 0), (1, 0))


def north(m):
    return (START[0] + m / M_PER_DEG, START[1])


def fake_route(segments, street="Test Avenue"):
    """A route due north whose elevation follows (length_m, grade_pct) segments."""
    total = sum(length for length, _ in segments)
    steps = [
        {"instruction": f"Bike north on {street}.", "street": street, "distance_m": total / 2,
         "points": [north(d) for d in range(0, int(total / 2) + 1, 20)]},
        {"instruction": "Turn right.", "street": None, "distance_m": total / 2,
         "points": [north(d) for d in range(int(total / 2), int(total) + 1, 20)]},
    ]
    return {"distance_m": total, "duration_s": total / 3.6, "description": f"via {street}", "steps": steps}


def profile(segments):
    def elev(d):
        z, at = 50.0, 0.0
        for length, pct in segments:
            z += min(max(d - at, 0), length) * pct / 100
            at += length
        return z
    return elev


@pytest.fixture
def fakes(monkeypatch):
    """Route between any two places along a profile set by the test; no bike-lane data."""
    state = {"segments": [(500, 0)]}
    monkeypatch.setattr(places, "resolve", lambda p: {"name": p.title(), "lat": START[0], "lng": START[1]})
    monkeypatch.setattr(stadia, "compute_bike_routes", lambda stops, **kw: [fake_route(state["segments"])])
    real_analyze = grade.analyze_route

    def analyze(steps, elevation_fn=None):
        elev = profile(state["segments"])
        return real_analyze(steps, lambda pts: [elev(haversine_m(START, p)) for p in pts])

    monkeypatch.setattr(grade, "analyze_route", analyze)
    monkeypatch.setattr(tools.bike_lanes, "load", lambda: None)
    monkeypatch.setattr(tools.scenery, "load", lambda: (None, None))  # never the real data files
    monkeypatch.setattr(tools.bridges, "crossings", lambda pts: state.get("bridges", []))
    return state


def test_flat_route_suits_flattest_elevation_score(fakes):
    out = json.loads(tools.plan_bike_route("Columbus Circle", "The Battery"))
    [r] = out["routes"]
    assert r["meets_limits"] is True
    assert r["suitable_for_elevation_score"]["1"] == "yes"
    assert out["resolved_places"] == ["Columbus Circle", "The Battery"]
    assert "note" not in out
    assert r["route_id"] in tools.ROUTES


def test_steep_descent_passes(fakes):
    fakes["segments"] = [(200, 0), (150, -10), (200, 0)]
    out = json.loads(tools.plan_bike_route("A", "B"))
    r = out["routes"][0]
    assert r["meets_limits"] is True and "note" not in out
    assert "steepest_descent" not in r
    assert r["steepest_climb"] == {"grade_pct": 0.0, "street": None}


def test_long_steep_climb_fails_with_actionable_note(fakes):
    fakes["segments"] = [(200, 0), (150, 8), (200, 0)]
    out = json.loads(tools.plan_bike_route("A", "B"))
    r = out["routes"][0]
    assert r["meets_limits"] is False
    assert r["stretches_over_limits"]["uphill_too_long_to_walk"] == 1
    assert "get_grade_details" in out["note"]

    details = json.loads(tools.get_grade_details(r["route_id"]))
    [s] = details["stretches"]
    assert s["max_grade_pct"] == pytest.approx(8, abs=0.3)
    assert details["showing"] == "stretches over the limits"


def test_short_climb_is_walked_not_failed(fakes):
    fakes["segments"] = [(200, 0), (30, 7), (200, 0)]
    r = json.loads(tools.plan_bike_route("A", "B"))["routes"][0]
    assert r["meets_limits"] is True
    assert r["stretches_over_limits"]["short_climbs_to_walk"] == 1


def test_place_not_found_is_returned_as_error(monkeypatch):
    def missing(p):
        raise stadia.MapsError("Could not find 'Nowhere' in New York City. Call find_place to look it up.")
    monkeypatch.setattr(places, "resolve", missing)
    assert "find_place" in json.loads(tools.plan_bike_route("Nowhere", "The Battery"))["error"]


def test_unknown_route_id():
    assert json.loads(tools.get_grade_details("abc123"))["error"] == "route_id abc123 not found. Call plan_bike_route first."


def test_cue_sheet_names_unnamed_steps():
    steps = [{"instruction": "Turn right.", "street": None, "distance_m": 100},
             {"instruction": "Turn left onto Hudson River Greenway.", "street": "Hudson River Greenway", "distance_m": 900}]
    assert tools.cue_sheet(steps)[0]["instruction"] == "Turn right (path toward Hudson River Greenway)."


def test_lidar_bridge_is_reported_without_a_note(fakes):
    fakes["bridges"] = [{"start": 20, "end": 60, "name": "Test Bridge", "deck_coverage": 0.9}]
    out = json.loads(tools.plan_bike_route("A", "B"))
    [b] = out["routes"][0]["bridges"]
    assert b == {"name": "Test Bridge", "at_mile": b["at_mile"], "length_m": 200, "deck_heights": "lidar"}
    assert "note_bridges" not in out


def test_bridge_without_deck_heights_gets_a_note(fakes):
    fakes["bridges"] = [{"start": 20, "end": 60, "name": None, "deck_coverage": 0.0},
                        {"start": 70, "end": 80, "name": "Half Bridge", "deck_coverage": 0.3}]
    out = json.loads(tools.plan_bike_route("A", "B"))
    a, b = out["routes"][0]["bridges"]
    assert (a["name"], a["deck_heights"]) == ("unnamed bridge", "estimated: straight ramp")
    assert b["deck_heights"] == "partly lidar (30%)"
    assert "straight ramp" in out["note_bridges"]


def test_no_bridge_note_without_bridges(fakes):
    out = json.loads(tools.plan_bike_route("A", "B"))
    assert "bridges" not in out["routes"][0] and "note_bridges" not in out


@pytest.fixture
def docks(fakes, monkeypatch):
    """Citi Bike end docks near the destination, nearest first; walks of 200 m."""
    def dock(name, open_, m):
        return {"id": name, "name": name, "lat": START[0], "lng": START[1],
                "docks": open_, "straight_m": m, "as_of": "2026-12-07T19:00:00+00:00"}

    state = {"ends": [dock("Nearly Full", 1, 80), dock("Roomy", 9, 150), dock("Also Roomy", 5, 300)]}
    monkeypatch.setattr(tools.citibike, "nearest_with_docks", lambda lat, lng, limit: state["ends"])
    walk = {"distance_m": 200, "duration_s": 150, "steps": [{"points": [north(0), north(200)]}]}
    monkeypatch.setattr(stadia, "compute_walk", lambda a, b: walk)
    rode = []
    monkeypatch.setattr(stadia, "compute_bike_routes",
                        lambda stops, **kw: rode.append([s["name"] for s in stops]) or [fake_route(fakes["segments"])])
    state["rode"] = rode
    state["dock"] = dock
    return state


def test_bike_share_rides_from_origin_to_a_roomy_end_dock(docks):
    out = json.loads(tools.plan_bike_route("Columbus Circle", "The Battery", use_bike_share=True))
    assert docks["rode"] == [["Columbus Circle", "Citi Bike dock: Roomy"]]  # skips the nearly full nearer dock
    share = out["bike_share"]
    assert share["end_dock"] == {"name": "Roomy", "open_docks": 9, "walk_m": 200, "walk_minutes": 2}
    assert share["backup_end_docks"][0].startswith("Also Roomy (5 open")
    assert "warning" not in share
    r = out["routes"][0]
    assert r["minutes"] + 2 <= r["total_minutes_with_walking"] <= r["minutes"] + 3  # 2.5 min walk, rounded
    geo = tools.route_geojson(r["route_id"])
    assert [w["kind"] for w in geo["properties"]["walks"]] == ["from_end_dock"]
    assert [d["name"] for d in geo["properties"]["docks"]] == ["Citi Bike dock: Roomy"]
    backups = geo["properties"]["backup_docks"]  # the map marks them, not only the text
    assert backups[0]["name"] == "Also Roomy" and backups[0]["open_docks"] == 5 and "lat" in backups[0]
    assert "_backup_docks" not in share


def test_map_colors_runs_by_grade_on_a_ramp(fakes):
    fakes["segments"] = [(200, 0), (200, 4), (200, 8), (200, 0)]
    out = json.loads(tools.plan_bike_route("A", "B", max_uphill_pct=10))
    feats = tools.route_geojson(out["routes"][0]["route_id"])["features"]
    steady = [f["properties"]["grade_pct"] for f in feats
              if len(f["geometry"]["coordinates"]) > 8]  # the long runs, not the 30 m blends between them
    assert steady == [0.0, 4.0, 8.0, 0.0]


def test_nearly_full_dock_is_used_with_a_warning_when_nothing_better(docks):
    docks["ends"] = [docks["dock"]("Nearly Full", 1, 80)]
    share = json.loads(tools.plan_bike_route("A", "B", use_bike_share=True))["bike_share"]
    assert share["end_dock"]["name"] == "Nearly Full" and "nearly full" in share["warning"]


def test_no_dock_in_reach_says_what_to_do(docks):
    docks["ends"] = []
    out = json.loads(tools.plan_bike_route("The Battery", "Snug Harbor", use_bike_share=True))
    assert "Staten Island" in out["error"] and "use_bike_share=false" in out["error"]
    assert docks["rode"] == []


def test_own_bike_has_no_dock_legs(docks):
    out = json.loads(tools.plan_bike_route("A", "B"))
    assert "bike_share" not in out and docks["rode"] == [["A", "B"]]
    assert "total_minutes_with_walking" not in out["routes"][0]
