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
    # Index: half the share beside the park (0-100 m) or on the greenway (200-400 m), each reaching a
    # little past its ends; half tree cover, where those stretches count as fully green and the street
    # stretch between them has no trees (the one tree is inside the park).
    green = 0.25 + 0.5 + 2 * reach
    assert out["index"] == pytest.approx(green, abs=0.03)


def test_a_park_with_no_inventoried_trees_still_counts_as_green(tmp_path):
    """The tree inventory is of street trees: Central Park's interior has almost none in it."""
    pts, dist = route()
    no_lanes = greenway_lanes(tmp_path, "G", 5000, 5010)
    in_park = scenery.measure(pts, dist, trees=trees((9000, 0)), parks=scenery.Parks([park("Central Park", 0, 400)]), lanes=no_lanes)
    street = scenery.measure(pts, dist, trees=trees((9000, 0)), parks=scenery.Parks([park("Far", 5000, 5100)]), lanes=no_lanes)
    assert in_park["trees_per_100m"] == 0 and in_park["index"] == 1.0
    assert street["index"] == 0.0
    # A tree-lined street with no park scores on its trees alone: 15 trees per 100 m is full cover.
    lined = trees(*[(d, 8) for d in range(0, 401, 6)])
    assert scenery.measure(pts, dist, trees=lined, parks=scenery.Parks([park("Far", 5000, 5100)]),
                           lanes=no_lanes)["index"] == pytest.approx(0.5, abs=0.02)


def test_missing_layers_are_reported_not_scored(tmp_path):
    pts, dist = route()
    out = scenery.measure(pts, dist, trees=trees((50, 5)), parks=None, lanes=greenway_lanes(tmp_path, "G", 0, 10))
    assert out["missing"] == ["parks"] and "index" not in out and out["trees_per_100m"] == 0.2


@pytest.fixture
def two_routes(fakes, monkeypatch):
    """plan_bike_route returns two equal routes; the second is greener."""
    monkeypatch.setattr(tools, "SAME_ROUTE_SHARE", 1.01)  # the fakes share one line: keep both anyway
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


# --- Green detours ---

TRIP = ({"name": "A", "lat": START[0], "lng": START[1]},
        {"name": "B", "lat": at(1000)[0], "lng": at(1000)[1]})  # 1 km due north


def test_a_park_beside_the_trip_is_a_detour_when_there_is_time(tmp_path):
    p = scenery.Parks([park("Big Park", 200, 800, west_m=150, east_m=300)])  # 150 m east, 600 m long
    [a] = scenery.anchors(*TRIP, detour_ratio=1.5, parks=p)
    assert a["kind"] == "park" and a["name"] == "Big Park"
    assert 500 <= a["green_m"] <= 700  # ridden from its south end to its north end
    entry, inside, exit_ = a["waypoints"]
    assert entry["lat"] < inside["lat"] < exit_["lat"]  # in the direction of travel, through the middle
    assert inside["lng"] > entry["lng"] + 40 / M_PER_DEG_LNG  # well inside, not on the edge by the street


def test_no_detour_when_running_late():
    p = scenery.Parks([park("Big Park", 200, 800, west_m=150, east_m=300)])
    assert scenery.anchors(*TRIP, detour_ratio=1.05, parks=p) == []  # 150 m out and back is over 5%


def test_small_and_far_parks_are_skipped():
    p = scenery.Parks([park("Pocket Park", 400, 450, west_m=20, east_m=60),  # 0.2 ha
                       park("Broadway Malls", 0, 1000, west_m=40, east_m=60),  # 2 ha, but a 20 m median
                       park("Far Park", 200, 800, west_m=900, east_m=1100)])  # outside the 1.5x ellipse
    assert scenery.anchors(*TRIP, detour_ratio=1.5, parks=p) == []


def test_a_greenway_alongside_is_a_detour(tmp_path):
    lanes = greenway_lanes(tmp_path, "Test Greenway", 100, 900)
    [a] = scenery.anchors(*TRIP, detour_ratio=1.3, lanes=lanes)
    assert a["kind"] == "greenway" and a["name"] == "Test Greenway" and a["green_m"] >= 700


def test_scenery_lover_gets_a_green_detour_within_the_allowance(fakes, monkeypatch):
    anchor = {"kind": "park", "name": "Big Park", "green_m": 600,
              "waypoints": [{"name": "in", "lat": START[0], "lng": START[1]}, {"name": "out", "lat": START[0], "lng": START[1]}]}
    monkeypatch.setattr(tools.scenery, "anchors", lambda *a, **k: [anchor])
    monkeypatch.setattr(tools, "SAME_ROUTE_SHARE", 1.01)  # the fakes share one line: keep both anyway
    direct, detour = fake_route([(1000, 0)]), fake_route([(1200, 0)], street="Park Drive")
    monkeypatch.setattr(stadia, "compute_bike_routes", lambda stops, **kw: [detour] if len(stops) > 2 else [direct])

    def plan(scenery_score, speed):
        p = rp.from_survey(rp.SurveyAnswers(scenery=scenery_score, speed=speed, use_bike_share=False))
        token = tools.PROFILE.set(p)
        try:
            return json.loads(tools.plan_bike_route("A", "B"))["routes"]
        finally:
            tools.PROFILE.reset(token)

    relaxed = plan(scenery_score=5, speed=1)  # wants green, has time (1.5x allowance)
    [green] = [r for r in relaxed if r.get("green_detour")]
    assert green["green_detour"] == {"through": "Big Park", "kind": "park"}
    assert green["extra_miles_vs_shortest"] == pytest.approx(200 / 1609.34, abs=0.02)
    assert not any(r.get("green_detour") for r in plan(scenery_score=5, speed=5))  # 1.2x is over 1.05x
    assert not any(r.get("green_detour") for r in plan(scenery_score=3, speed=1))  # didn't ask for scenery


def test_routes_that_retrace_a_better_one_are_dropped(fakes, monkeypatch):
    # Three routes: the first two follow the same line, the third runs 300 m to the east.
    east = fake_route([(500, 0)], "East Street")
    for step in east["steps"]:
        step["points"] = [(lat, lng + 300 / M_PER_DEG_LNG) for lat, lng in step["points"]]
    monkeypatch.setattr(stadia, "compute_bike_routes", lambda stops, **kw: [
        fake_route([(500, 0)], "Main Street"), fake_route([(500, 0)], "Main Street Again"), east])
    routes = json.loads(tools.plan_bike_route("A", "B"))["routes"]
    assert len(routes) == 2 and "East Street" in routes[-1]["streets_in_order"]
