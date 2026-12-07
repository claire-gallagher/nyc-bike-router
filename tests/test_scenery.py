"""Scenery metric on synthetic trees, parks, and greenways; ranking and the critic's greener-route check."""

import json

import pytest

import bike_lanes
import rider_profile as rp
import scenery
import stadia
import tools
from grade import haversine_m
from route_agents import critic
from test_tools import fakes, fake_route  # noqa: F401  (fixture and helper: synthetic route due north)

START = (40.78, -73.97)  # same as test_tools
M_PER_DEG_LAT = haversine_m((0, 0), (1, 0))
M_PER_DEG_LNG = haversine_m((START[0], 0), (START[0], 1))


def at(north_m: float, east_m: float = 0.0) -> tuple[float, float]:
    return (START[0] + north_m / M_PER_DEG_LAT, START[1] + east_m / M_PER_DEG_LNG)


def route(total_m=400):
    pts = [at(d) for d in range(0, total_m + 1, 5)]
    return pts, [float(d) for d in range(0, total_m + 1, 5)]


def trees(*spots):
    lat, lng = zip(*(at(n, e) for n, e in spots))
    return scenery.Trees(lat, lng)


def park(name, south_m, north_m, west_m=5, east_m=60):
    ring = [at(south_m, west_m), at(south_m, east_m), at(north_m, east_m), at(north_m, west_m), at(south_m, west_m)]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[lng, lat] for lat, lng in ring]]},
            "properties": {"name": name}}


def greenway_lanes(tmp_path, name, south_m, north_m):
    line = [[lng, lat] for lat, lng in (at(south_m), at(north_m))]
    path = tmp_path / "lanes.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": line},
         "properties": {"street": name.upper(), "ft_facilit": "Protected", "tf_facilit": "Protected", "gwsystem": name}}]}))
    return bike_lanes.BikeLanes(str(path))


def test_trees_within_reach_are_counted_once():
    t = trees((100, 10), (100, -12), (200, 30), (500, 0))  # two beside the route, one too far east, one past the end
    pts, _ = route()
    assert len(t.near(pts)) == 2  # every route point near a tree finds it, but it counts once


def test_park_share_and_names():
    pts, dist = route()
    p = scenery.Parks([park("Riverside Park", 0, 200)])
    at_ = p.beside(pts)
    assert at_[0] == "Riverside Park" and at_[-1] is None
    assert scenery._share(at_, dist) == pytest.approx(0.5 + scenery.PARK_M / 400, abs=0.02)  # reach past its end


def test_greenway_share_comes_from_dot_gwsystem(tmp_path):
    pts, dist = route()
    lanes = greenway_lanes(tmp_path, "Hudson River Greenway", 200, 400)
    out = scenery.measure(pts, dist, trees=trees((50, 5)), parks=scenery.Parks([park("P", 0, 100)]), lanes=lanes)
    reach = bike_lanes.MATCH_M / 400  # matching reaches a little past each end
    assert out["greenway_share"] == pytest.approx(0.5 + reach, abs=0.02) and out["greenways"] == ["Hudson River Greenway"]
    # Index: half tree cover (1 tree in 400 m = 0.25/100 m), half the share beside the park (0-100 m)
    # or on the greenway (200-400 m), each reaching a little past its ends.
    green = 0.25 + 0.5 + 2 * reach
    assert out["index"] == pytest.approx(0.5 * 0.25 / scenery.TREES_FULL + 0.5 * green, abs=0.03)


def test_missing_layers_are_reported_not_scored(tmp_path):
    pts, dist = route()
    out = scenery.measure(pts, dist, trees=trees((50, 5)), parks=None, lanes=greenway_lanes(tmp_path, "G", 0, 10))
    assert out["missing"] == ["parks"] and "index" not in out and out["trees_per_100m"] == 0.2


@pytest.fixture
def two_routes(fakes, monkeypatch):
    """plan_bike_route returns two equal routes; the second is greener."""
    monkeypatch.setattr(stadia, "compute_bike_routes",
                        lambda stops, **kw: [fake_route([(500, 0)], "Plain Street"), fake_route([(500, 0)], "Park Drive")])
    greens = iter([{"index": 0.2, "trees_per_100m": 3.0}, {"index": 0.8, "trees_per_100m": 12.0}])
    monkeypatch.setattr(tools.scenery, "measure", lambda *a, **k: next(greens))


def plan_with(score):
    token = tools.PROFILE.set(rp.from_survey(rp.SurveyAnswers(scenery=score, use_bike_share=False)))
    try:
        return json.loads(tools.plan_bike_route("A", "B"))["routes"]
    finally:
        tools.PROFILE.reset(token)


def test_scenery_lover_gets_the_greener_route_first(two_routes):
    assert plan_with(5)[0]["description"] == "via Park Drive"


def test_neutral_scenery_score_ignores_greenery(two_routes):
    assert plan_with(3)[0]["description"] == "via Plain Street"  # same safety and length: original order


def test_critic_sends_back_a_plainer_pick_for_a_scenery_lover(two_routes):
    plain = next(r for r in plan_with(5) if r["description"] == "via Plain Street")
    p = rp.from_survey(rp.SurveyAnswers(scenery=5, use_bike_share=False))
    issues, _ = critic.check_route(plain["route_id"], p)
    [i] = [i for i in issues if i.kind == "scenery"]
    assert i.severity == "must_fix" and "Park Drive" in i.detail
    neutral = rp.from_survey(rp.SurveyAnswers(scenery=3, use_bike_share=False))
    assert not [i for i in critic.check_route(plain["route_id"], neutral)[0] if i.kind == "scenery"]
