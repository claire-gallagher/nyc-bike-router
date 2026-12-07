"""Tests for the parts of the new features that already work: bridge smoothing and the approval gate."""

import pytest

import bridges
import gpx


def test_bridge_run_is_interpolated_between_abutments():
    assert bridges.smooth_bridges([10, 0, 0, 20], [False, True, True, False]) == pytest.approx([10, 13.33, 16.67, 20], abs=0.01)


def test_bridge_at_route_end_becomes_gap():
    assert bridges.smooth_bridges([10, 0, 0], [False, True, True]) == [10, None, None]


def test_export_refused_until_approved(monkeypatch):
    monkeypatch.setattr(gpx, "APPROVED", set())
    with pytest.raises(gpx.NotApproved):
        gpx.to_gpx("abc", {})
    gpx.approve("abc")
    with pytest.raises(NotImplementedError):  # writer still a stub
        gpx.to_gpx("abc", {})


def test_survey_scores_map_to_profile():
    import rider_profile
    from grade import ELEVATION_LIMITS

    flat_slow = rider_profile.from_survey(rider_profile.SurveyAnswers(elevation=1, speed=1, scenery=5))
    assert flat_slow.max_uphill_pct == ELEVATION_LIMITS[1]["max_uphill_pct"]
    assert flat_slow.hill_weight == 1.0 and flat_slow.scenery_weight == 1.0
    assert flat_slow.max_detour_ratio == 1.5

    hilly_fast = rider_profile.from_survey(rider_profile.SurveyAnswers(elevation=5, speed=5, scenery=1))
    assert hilly_fast.max_uphill_pct == ELEVATION_LIMITS[5]["max_uphill_pct"]
    assert hilly_fast.hill_weight == 0.0 and hilly_fast.scenery_weight == 0.0
    assert hilly_fast.max_detour_ratio < flat_slow.max_detour_ratio
    assert hilly_fast.protected_lane_weight < flat_slow.protected_lane_weight


def test_survey_scores_default_to_neutral_and_reject_out_of_range():
    import pydantic

    import rider_profile

    a = rider_profile.SurveyAnswers()
    assert (a.elevation, a.speed, a.scenery) == (3, 3, 3)
    with pytest.raises(pydantic.ValidationError):
        rider_profile.SurveyAnswers(elevation=6)
