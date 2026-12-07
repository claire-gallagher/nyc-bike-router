"""Bridge matching on a synthetic bridge file: a 300 m bridge running due north."""

import importlib.util
import json

import pytest

import numpy as np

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


def test_touching_a_bridge_end_is_not_a_crossing(br):
    # Rides north up to the bridge's south end at 100 m, then turns east along the street.
    pts = [at(d) for d in range(0, 101, 5)] + [at(100, e) for e in range(5, 201, 5)]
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


@pytest.fixture
def decks(tmp_path):
    """LiDAR deck cells every 2 m from 110 m to 390 m north, humping from 12 m to 40 m and back to 18 m,
    with a 50 m hole (290-340 m) and one stray reading from a lower level."""
    rows = []
    for d in range(110, 391, 2):
        if 290 <= d <= 340:
            continue
        z = 12 + 28 * (d - 110) / 140 if d <= 250 else 40 - 22 * (d - 250) / 140
        rows.append((*at(d), 8.0 if d == 150 else z))
    lat, lng, z = map(np.array, zip(*rows))
    path = tmp_path / "decks.npz"
    np.savez(path, lat=lat, lng=lng, z=z.astype(np.float32))
    return bridges.Decks(path)


def test_lidar_decks_keep_the_hump(br, decks):
    pts = north_route()
    raw = [10.0 if i * 5 < 90 else 20.0 if i * 5 > 410 else 0.0 for i in range(len(pts))]
    mask = bridges.bridge_mask(pts, br)
    out = bridges.smooth_bridges(raw, mask, bridges.deck_heights(pts, mask, decks))
    top = max(out)
    assert 38 <= top <= 40  # the hump survives
    assert out.index(top) * 5 in range(240, 261)
    hole = out[295 // 5:340 // 5]
    assert hole == sorted(hole, reverse=True)  # the hole is bridged by a straight line down
    assert out[0] == 10.0 and out[-1] == 20.0  # ground either side is untouched
    assert out[150 // 5] > 15  # the stray 8 m reading from a lower level is dropped by the median


def test_crossings_report_deck_coverage(br, decks):
    [c] = bridges.crossings(north_route(), br, decks)
    assert c["name"] == "Test Bridge"
    assert 0.6 <= c["deck_coverage"] <= 0.85  # deck cells cover 110-390 m minus the 50 m hole


def test_without_deck_heights_a_bridge_is_a_straight_ramp(br):
    pts = north_route()
    raw = [10.0 if i * 5 < 90 else 20.0 if i * 5 > 410 else 0.0 for i in range(len(pts))]
    out = bridges.smooth_bridges(raw, bridges.bridge_mask(pts, br), [None] * len(pts))
    steps = {round(b - a, 6) for a, b in zip(out, out[1:]) if b != a}
    assert len(steps) == 1  # one constant slope from bank to bank


def test_missing_deck_file_falls_back_to_straight_ramps(br, monkeypatch, tmp_path):
    monkeypatch.setattr(bridges, "DECKS_PATH", tmp_path / "nope.npz")
    monkeypatch.setattr(bridges, "_decks", None)
    assert bridges.load_decks() is None
    pts = north_route()
    mask = bridges.bridge_mask(pts, br)
    assert any(mask) and bridges.deck_heights(pts, mask) == [None] * len(pts)
    [c] = bridges.crossings(pts, br)
    assert c["deck_coverage"] == 0.0  # plan_bike_route reports this as "estimated: straight ramp"


def test_thin_takes_the_median_per_cell():
    spec = importlib.util.spec_from_file_location("prep_bridge_decks", "scripts/prep_bridge_decks.py")
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)
    xyz = np.array([[0.5, 0.5, 10.0], [1.5, 1.0, 11.0], [0.2, 1.9, 30.0], [2.5, 0.5, 5.0]])
    out = prep.thin(xyz, 2.0)
    assert out.tolist() == [[1.0, 1.0, 11.0], [3.0, 1.0, 5.0]]
