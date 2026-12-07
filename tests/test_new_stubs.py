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
