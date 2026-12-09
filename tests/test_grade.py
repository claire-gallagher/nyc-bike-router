"""Grade engine tests on synthetic routes: a straight line north with a known elevation profile."""

import pytest

from grade import ARTIFACT_PCT, analyze_route, data_gaps, find_stretches, haversine_m, resample, steepest_climb, suitability

START = (40.80, -73.95)
M_PER_DEG_LAT = haversine_m((0, 0), (1, 0))


def north(m: float) -> tuple[float, float]:
    return (START[0] + m / M_PER_DEG_LAT, START[1])


def straight_steps(total_m: float, street: str = "Test Ave") -> list[dict]:
    """One step running due north, with a vertex every 20 m like a real polyline."""
    return [{"street": street, "points": [north(d) for d in range(0, int(total_m) + 1, 20)]}]


def profile(segments: list[tuple[float, float]]):
    """Elevation function of distance for consecutive (length_m, grade_pct) segments, starting at 50 m."""
    def elev(d: float) -> float:
        z, at = 50.0, 0.0
        for length, pct in segments:
            run = min(max(d - at, 0), length)
            z += run * pct / 100
            at += length
        return z
    return elev


def fake_source(elev, missing=lambda d: False):
    """An elevation_fn for analyze_route that reads a synthetic profile."""
    def fn(points):
        dists = [haversine_m(START, p) for p in points]
        return [None if missing(d) else elev(d) for d in dists]
    return fn


def analyze(segments, **kw):
    total = sum(length for length, _ in segments)
    return analyze_route(straight_steps(total), elevation_fn=fake_source(profile(segments), **kw))


def test_resample_spacing_and_end():
    points, dists, streets = resample(straight_steps(103), 5)
    assert dists[:3] == [0.0, 5.0, 10.0]
    assert dists[-1] == pytest.approx(100, abs=0.5)  # last polyline vertex is at 100 m
    assert all(5 - 1e-6 <= b - a <= 5 + 1e-6 for a, b in zip(dists, dists[1:]))
    assert set(streets) == {"Test Ave"}


def test_unnamed_steps_take_previous_street():
    steps = [
        {"street": "Broadway", "points": [north(0), north(50)]},
        {"street": None, "points": [north(50), north(100)]},
    ]
    _, _, streets = resample(steps, 5)
    assert set(streets) == {"Broadway"}


def test_flat_route_has_no_stretches():
    a = analyze([(300, 0)])
    assert find_stretches(a, 4) == []
    assert steepest_climb(a) == (0.0, None)


def test_sustained_climb():
    a = analyze([(100, 0), (100, 6), (100, 0)])
    [s] = find_stretches(a, max_up=4)
    assert s.max_grade_pct == pytest.approx(6, abs=0.2)
    assert s.sustained_grade_pct == pytest.approx(6, abs=0.2)
    assert s.elevation_change_m == pytest.approx(6, abs=0.5)
    assert 90 <= s.length_m <= 140
    assert s.street == "Test Ave" and not s.possible_artifact
    assert steepest_climb(a) == (pytest.approx(6, abs=0.2), "Test Ave")
    # The same climb is fine for a rider whose limit is above 6%.
    assert find_stretches(a, max_up=7) == []


def test_descents_are_never_flagged():
    a = analyze([(100, 0), (150, -10), (100, 0)])
    assert find_stretches(a, max_up=1) == []
    assert steepest_climb(a) == (0.0, None)


def test_short_window_reports_brief_steep_peak():
    # 15 m at 10%: the 10 m window sees the full 10%, the 30 m window only about half.
    [s] = find_stretches(analyze([(100, 0), (15, 10), (100, 0)]), 4)
    assert s.max_grade_pct > 8
    assert s.sustained_grade_pct < 6


def test_tiny_bumps_are_ignored():
    # 10 m at 6% is only 0.6 m of gain: under MIN_CHANGE_M, so not a stretch.
    a = analyze([(100, 0), (10, 6), (100, 0)])
    assert find_stretches(a, 4) == []
    assert steepest_climb(a) == (0.0, None)


def test_implausible_grade_is_flagged_as_artifact():
    a = analyze([(100, 0), (20, 20), (100, 0)])
    [s] = find_stretches(a, 4)
    assert s.possible_artifact
    assert steepest_climb(a) == (0.0, None)  # artifacts are skipped


def test_real_climb_next_to_an_artifact_still_counts_as_steepest():
    # 8% climb, 1.2% between, then a 20% artifact. At the 1% threshold all three merge into
    # one stretch that is set aside as an artifact; at a 4% limit the 8% climb stands alone.
    a = analyze([(100, 0), (60, 8), (40, 1.2), (20, 20), (100, 0)])
    assert steepest_climb(a) == (0.0, None)
    assert steepest_climb(a, 4)[0] == pytest.approx(8, abs=0.3)


def test_missing_elevation_is_reported_as_gap():
    a = analyze([(300, 0)], missing=lambda d: 99 < d < 151)
    [gap] = data_gaps(a)
    assert gap["start_m"] == 100 and gap["end_m"] == 150
    assert gap["streets"] == ["Test Ave"]
    assert a.short_pct[25] is None  # 125 m


def verdicts(a):
    return {level: v["verdict"] for level, v in suitability(a).items()}


def test_suitability_by_elevation_score():
    # A sustained 6% climb (9 m, too much to walk): over the limits for scores 1 and 2 (3%, 5%), fine from 3 (7%) up.
    a = analyze([(100, 0), (150, 6), (100, 0)])
    assert verdicts(a) == {1: "no", 2: "no", 3: "yes", 4: "yes", 5: "yes"}


def test_descents_never_fail_a_score():
    assert set(verdicts(analyze([(100, 0), (150, -10), (100, 0)])).values()) == {"yes"}


def test_short_climb_is_walkable():
    # 30 m at 6%: 1.8 m. Over score 1's 3% limit, but short enough to walk.
    up = suitability(analyze([(100, 0), (30, 6), (100, 0)]))
    assert up[1] == {"verdict": "yes", "short_climbs_to_walk": 1}


def test_long_climb_fails():
    assert verdicts(analyze([(100, 0), (150, 6), (100, 0)]))[2] == "no"  # 9 m up at 6%, limit 5%


def test_short_steep_pitch_fails_only_when_100m_grade_is_over_limit():
    # 60 m at 9% (5.4 m up): averaged over 100 m that is 5.4%, so it fails at 3% and 5% but a
    # rider who chose 7% can push through it.
    v = verdicts(analyze([(200, 0), (60, 9), (200, 0)]))
    assert (v[1], v[2], v[3]) == ("no", "no", "yes")


def test_sustained_gentle_climb_fails_a_low_limit():
    v = verdicts(analyze([(200, 0), (300, 4), (200, 0)]))  # 12 m up at 4%
    assert (v[1], v[2]) == ("no", "yes")


def test_suitability_unknown_with_gaps():
    a = analyze([(300, 0)], missing=lambda d: 99 < d < 151)
    assert set(verdicts(a).values()) == {"unknown"}
    assert set(verdicts(a)) == {1, 2, 3, 4, 5}


def test_artifacts_do_not_count_against_scores():
    assert verdicts(analyze([(100, 0), (20, 20), (100, 0)]))[1] == "yes"


def test_short_steep_core_counts_the_whole_climb():
    # A long 2% climb with a 20 m core at 4.5%: the core alone gains < 1 m, but the climb gains ~5 m.
    a = analyze([(100, 0), (100, 2), (20, 4.5), (100, 2), (100, 0)])
    [s] = find_stretches(a, 4)
    assert s.max_grade_pct > 4
    assert s.elevation_change_m == pytest.approx(4.9, abs=0.4)


def test_steep_bits_of_one_hill_are_one_stretch():
    # One 15 m climb with two steep pitches separated by a gentler middle: a single stretch.
    a = analyze([(100, 0), (40, 6), (40, 2.5), (40, 6), (100, 0)])
    [s] = find_stretches(a, 4)
    assert s.elevation_change_m == pytest.approx(5.8, abs=0.4)
    assert s.length_m >= 110


def test_bike_limits_get_looser_with_each_score():
    from grade import ELEVATION_LIMITS

    ups = [ELEVATION_LIMITS[k]["max_uphill_pct"] for k in range(1, 6)]
    assert ups == sorted(set(ups))
    assert all(set(v) == {"max_uphill_pct"} for v in ELEVATION_LIMITS.values())  # no descent limits
