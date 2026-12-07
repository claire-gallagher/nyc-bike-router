"""Bridge matching on a synthetic bridge file: a 300 m bridge running due north."""

import importlib.util
import json

import pytest

import bridges
from grade import haversine_m

START = (40.75, -73.96)
M_PER_DEG_LAT = haversine_m((0, 0), (1, 0))
M_PER_DEG_LNG = haversine_m((START[0], 0), (START[0], 1))


def at(north_m: float, east_m: float = 0.0) -> tuple[float, float]:
    return (START[0] + north_m / M_PER_DEG_LAT, START[1] + east_m / M_PER_DEG_LNG)


def line(*pts):
    return [[lng, lat] for lat, lng in pts]


@pytest.fixture
def br(tmp_path):
    """Bridge from 100 m to 400 m north, in two OSM ways that meet at 250 m; one named."""
    features = [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": line(at(100), at(250))},
         "properties": {"name": "Test Bridge"}},
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": line(at(250), at(400))},
         "properties": {"name": None}},
    ]
    path = tmp_path / "bridges.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    return bridges.Bridges(path)


def north_route(total_m=500, east_m=0.0):
    return [at(d, east_m) for d in range(0, total_m + 1, 5)]


def test_route_along_bridge_is_one_named_span(br):
    pts = north_route()
    [span] = bridges.find_spans(pts, br)
    assert span["name"] == "Test Bridge"
    # Matched within MATCH_M of the ends: from ~90 m to ~410 m.
    assert 85 <= span["start"] * 5 <= 100 and 400 <= span["end"] * 5 <= 415


def test_street_under_the_bridge_is_not_on_it(br):
    # Runs east-west straight under the bridge at 200 m north.
    pts = [at(200, e) for e in range(-200, 201, 5)]
    assert bridges.find_spans(pts, br) == []


def test_parallel_street_beyond_match_distance_is_not_on_it(br):
    assert bridges.find_spans(north_route(east_m=30), br) == []


def test_bridge_deck_becomes_a_ramp_between_the_ends(br):
    pts = north_route()
    # Bare earth: 10 m on land, 0 m in the river under the bridge, 20 m on the far bank.
    raw = [10.0 if i * 5 < 90 else 20.0 if i * 5 > 410 else 0.0 for i in range(len(pts))]
    out = bridges.smooth_bridges(raw, bridges.bridge_mask(pts, br))
    assert min(out) == 10.0  # no more dip to the water
    assert out == sorted(out)  # a steady ramp up from 10 m to 20 m


def test_missing_bridge_file_fails_loudly(monkeypatch, tmp_path):
    monkeypatch.setattr(bridges, "BRIDGES_PATH", tmp_path / "nope.geojson")
    monkeypatch.setattr(bridges, "_bridges", None)
    with pytest.raises(RuntimeError, match="prep_bridges"):
        bridges.find_spans(north_route())


def test_lion_feature_to_bridge_feature():
    spec = importlib.util.spec_from_file_location("prep_bridges", "scripts/prep_bridges.py")
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)
    f = prep.to_feature({"geometry": {"type": "LineString", "coordinates": [[-73.99, 40.70], [-74.00, 40.71]]},
                         "properties": {"Street": "MANHATTAN BRIDGE BIKE PATH ", "SegmentID": "0012345", "NonPed": "D"}})
    assert f["properties"] == {"name": "Manhattan Bridge Bike Path", "segment_id": "0012345", "non_ped": "D"}
    assert f["geometry"]["coordinates"] == [[-73.99, 40.70], [-74.00, 40.71]]
    assert prep.to_feature({"geometry": {"type": "LineString", "coordinates": [[-73.99, 40.70]]},
                            "properties": {"Street": "X"}}) is None
