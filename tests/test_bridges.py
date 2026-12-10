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
    """LiDAR deck cells every 2 m from 110 m to 390 m north, humping from 12 m to 20 m (5.7%) and back to
    18 m, with a 50 m hole (290-340 m) and one stray reading from a lower level."""
    rows = []
    for d in range(110, 391, 2):
        if 290 <= d <= 340:
            continue
        z = 12 + 8 * (d - 110) / 140 if d <= 250 else 20 - 2 * (d - 250) / 140
        rows.append((*at(d), 6.0 if d == 150 else z))
    lat, lng, z = map(np.array, zip(*rows))
    path = tmp_path / "decks.npz"
    np.savez(path, lat=lat, lng=lng, z=z.astype(np.float32))
    return bridges.Decks(path)


def test_lidar_decks_keep_the_hump(br, decks):
    pts = north_route()
    raw = [10.0 if i * 5 < 90 else 20.0 if i * 5 > 410 else 0.0 for i in range(len(pts))]
    mask = bridges.bridge_mask(pts, br)
    out = bridges.smooth_bridges(raw, mask, bridges.deck_heights(pts, mask, decks))
    on_deck = out[110 // 5:390 // 5]
    top = max(on_deck)
    assert 19.5 <= top <= 20  # the hump survives
    assert (110 // 5 + on_deck.index(top)) * 5 in range(240, 281)  # crown at 250 m; the 45 m average shifts it toward the gentle side
    hole = out[295 // 5:340 // 5]
    assert hole == sorted(hole, reverse=True)  # the hole is bridged by a straight line down
    assert out[0] == 10.0 and out[-1] == 20.0  # ground either side is untouched
    assert out[150 // 5] > 13.5  # the stray 6 m reading from a lower level is dropped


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


def test_bridge_area_can_skip_short_bridges(tmp_path):
    spec = importlib.util.spec_from_file_location("prep_bridge_decks", "scripts/prep_bridge_decks.py")
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)
    def seg(name, lat0, lat1, non_ped=""):
        return {"type": "Feature", "properties": {"name": name, "non_ped": non_ped},
                "geometry": {"type": "LineString", "coordinates": [[-73.99, lat0], [-73.99, lat1]]}}
    # A 600 m bridge drawn as two segments, a 100 m overpass, and a vehicles-only deck.
    path = tmp_path / "bridges.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [
        seg("Long Bridge", 40.700, 40.7027), seg("Long Bridge", 40.7027, 40.7054),
        seg("Overpass", 40.710, 40.7109), seg("Expressway", 40.720, 40.730, non_ped="V")]}))
    everything = prep.bridge_area(path)
    long_only = prep.bridge_area(path, min_length_m=300)
    assert 0 < long_only.area < everything.area
    lng, lat = -73.99, 40.7105  # on the overpass
    x, y = prep.TO_UTM.transform(lng, lat)
    assert everything.contains(prep.shapely.Point(x, y)) and not long_only.contains(prep.shapely.Point(x, y))
    # The second pass: short pieces touching a long bridge (an approach under another name), not the
    # overpass across town.
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [
        seg("Long Bridge", 40.700, 40.7054), seg("Long Brdg Approach", 40.7054, 40.7063),
        seg("Overpass", 40.710, 40.7109)]}))
    connected = prep.bridge_area(path, min_length_m=300, touching_m=30)
    x, y = prep.TO_UTM.transform(-73.99, 40.7059)
    assert connected.contains(prep.shapely.Point(x, y))
    x, y = prep.TO_UTM.transform(-73.99, 40.7105)
    assert not connected.contains(prep.shapely.Point(x, y))


def test_a_short_run_from_another_level_is_dropped():
    # Deck rising 0.2 m per point, then 3 readings 5 m higher (a tower) before a gap with no LiDAR,
    # then the far side: the tower readings must not make a 5 m step.
    n = 60
    deck = [None] * n
    for k in range(5, 25):
        deck[k] = 30 + 0.2 * (k - 5)
    for k in range(25, 28):
        deck[k] = 39.0
    for k in range(45, 55):
        deck[k] = 34.0 - 0.2 * (k - 45)
    mask = [False] * 3 + [True] * 54 + [False] * 3
    raw = [10.0] * n
    out = bridges.smooth_bridges(raw, mask, deck)
    steps = [abs(out[k + 1] - out[k]) for k in range(5, 54)]  # the span, not the made-up ground at its ends
    assert max(steps) < 1.0  # no step from the tower readings
    assert out[26] < 35  # interpolated between the two sides, not at the tower's 39 m


def test_drop_stray_levels_keeps_everything_when_no_group_is_long():
    ks, zs = [1, 2, 3, 4], [10.0, 15.0, 10.0, 15.0]
    assert bridges.drop_stray_levels(ks, zs) == (ks, zs)


def test_missing_readings_alone_do_not_drop_a_deck():
    # A deck with holes every few points (no jumps): every reading is kept.
    ks = [k for k in range(40) if k % 4]
    zs = [20 + 0.1 * k for k in ks]
    assert bridges.drop_stray_levels(ks, zs) == (ks, zs)


def test_a_one_meter_step_between_levels_becomes_a_gentle_rise():
    n = 50
    deck = [20.0] * 25 + [21.1] * 25  # 1.1 m in 5 m would read as a 22% grade
    mask = [True] * n
    out = bridges.smooth_bridges([20.0] * n, mask, deck)
    assert max(abs(out[k + 1] - out[k]) for k in range(n - 1)) < 0.2  # under 4% per 5 m step


def test_centered_mean_keeps_a_steady_ramp():
    ramp = [10 + 0.25 * k for k in range(30)]  # 5% at 5 m spacing
    assert bridges._centered_mean(ramp, 9) == pytest.approx(ramp)


def test_averaging_never_reaches_across_a_gap():
    # Two flat stretches 4 m apart with 100 m of no data between: each stays flat up to the gap.
    ks = list(range(0, 20)) + list(range(40, 60))
    zs = [30.0] * 20 + [34.0] * 20
    out = bridges._mean_by_stretch(ks, zs)
    assert out[:20] == [30.0] * 20 and out[20:] == [34.0] * 20


def test_readings_from_a_second_level_are_dropped():
    # A 3% ramp with every third reading from a level 6 m above (an upper deck or a viaduct).
    ks = list(range(40))
    ramp = [10 + 0.15 * k for k in ks]
    zs = [z + 6 if k % 3 == 0 else z for k, z in zip(ks, ramp)]
    kept_k, kept_z = bridges.drop_off_trend(ks, zs)
    assert all(k % 3 for k in kept_k[1:-1])  # the upper level is gone (the very ends have no trend)
    assert all(abs(z - ramp[k]) < 1e-9 for k, z in zip(kept_k[1:-1], kept_z[1:-1]))


def test_a_steady_ramp_keeps_every_reading():
    ks = list(range(30))
    zs = [10 + 0.3 * k for k in ks]  # 6%
    assert bridges.drop_off_trend(ks, zs) == (ks, zs)


def test_ramp_starts_at_the_rim_of_a_smeared_dip(br):
    # A street running gently downhill over a rail cut. The 10 m model smears the cut 40 m past the
    # bridge's mapped ends (90-410 m), so a ramp anchored at those ends would start in the dip and
    # climb out of it. Anchored at the rim, the deck keeps going downhill like the street.
    pts = north_route()

    def ground(d):
        depth = 5 * min(max(0, d - 50), max(0, 450 - d), 40) / 40
        return 10 - 0.01 * d - depth

    raw = [ground(i * 5) for i in range(len(pts))]
    out = bridges.smooth_bridges(raw, bridges.bridge_mask(pts, br), [None] * len(pts))
    assert all(b <= a + 1e-9 for a, b in zip(out, out[1:]))  # never climbs
    assert min(out) > 10 - 0.01 * 5 * len(pts) - 0.5  # and no dip left


def test_an_approach_climbing_to_a_bridge_is_kept(br):
    # Ground rising toward the bridge (an embankment) falls away from it: the rim rule leaves it alone.
    pts = north_route()
    raw = [min(i * 5, 90) / 10 if i * 5 < 90 else 9.0 if i * 5 > 410 else 0.0 for i in range(len(pts))]
    out = bridges.smooth_bridges(raw, bridges.bridge_mask(pts, br), [None] * len(pts))
    assert out[:17] == raw[:17]
