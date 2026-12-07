"""Offline tests for citibike.py: canned GBFS feeds, no network."""

import pytest

import citibike

DISCOVERY = {"data": {"en": {"feeds": [
    {"name": "station_information", "url": "https://gbfs.test/station_information.json"},
    {"name": "station_status", "url": "https://gbfs.test/station_status.json"},
]}}}
# Three docks north of a point at (40.75, -73.98): ~100 m, ~300 m, ~800 m away.
INFO = {"data": {"stations": [
    {"station_id": "near", "name": "Near Dock", "lat": 40.7509, "lon": -73.98, "capacity": 30},
    {"station_id": "mid", "name": "Mid Dock", "lat": 40.7527, "lon": -73.98, "capacity": 30},
    {"station_id": "far", "name": "Far Dock", "lat": 40.7572, "lon": -73.98, "capacity": 30},
]}}


def status_feed(**overrides):
    base = {"num_docks_available": 10, "is_installed": 1, "is_returning": 1}
    return {"last_updated": 1_800_000_000, "data": {"stations": [
        {"station_id": sid, **base, **overrides.get(sid, {})} for sid in ("near", "mid", "far")]}}


class FakeResponse:
    def __init__(self, data, status=200):
        self._data, self.status_code = data, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise citibike.requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._data


@pytest.fixture
def feeds(monkeypatch):
    state = {"status": status_feed(), "calls": []}

    def fake_get(url, timeout):
        state["calls"].append(url)
        if state.get("down"):
            return FakeResponse({}, status=503)
        return FakeResponse({"https://gbfs.citibikenyc.com/gbfs/gbfs.json": DISCOVERY,
                             "https://gbfs.test/station_information.json": INFO,
                             "https://gbfs.test/station_status.json": state["status"]}[url])

    monkeypatch.setattr(citibike.requests, "get", fake_get)
    monkeypatch.setattr(citibike, "_cache", {})
    return state


def test_nearest_with_docks_is_sorted_and_within_walking_distance(feeds):
    docks = citibike.nearest_with_docks(40.75, -73.98)
    assert [d["name"] for d in docks] == ["Near Dock", "Mid Dock"]  # Far Dock is past MAX_WALK_M
    assert 90 <= docks[0]["straight_m"] <= 110
    assert docks[0]["docks"] == 10
    assert docks[0]["as_of"].startswith("2027-01-15")


def test_full_or_closed_docks_are_skipped(feeds):
    feeds["status"] = status_feed(near={"num_docks_available": 0}, mid={"is_installed": 0})
    assert citibike.nearest_with_docks(40.75, -73.98) == []


def test_status_is_cached_for_a_minute(feeds, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(citibike.time, "time", lambda: now[0])
    citibike.status()
    citibike.status()
    status_calls = lambda: sum(u.endswith("station_status.json") for u in feeds["calls"])
    assert status_calls() == 1
    now[0] += 61
    citibike.status()
    assert status_calls() == 2


def test_feed_outage_tells_the_model_what_to_do(feeds):
    feeds["down"] = True
    with pytest.raises(citibike.CitiBikeError, match="use_bike_share=false"):
        citibike.nearest_with_docks(40.75, -73.98)
