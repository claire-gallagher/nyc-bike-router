"""GPX export and the approval gate, offline: synthetic routes, real XML parsed back."""

import json
import xml.etree.ElementTree as ET

import pytest

import gpx
import tools
from test_tools import docks, fakes  # noqa: F401  (fixtures: synthetic route due north, fake Citi Bike docks)

NS = {"g": gpx.NS}


@pytest.fixture(autouse=True)
def fresh_approvals(monkeypatch):
    monkeypatch.setattr(gpx, "APPROVED", {})


def plan(*args, **kw):
    out = json.loads(tools.plan_bike_route(*args, **kw))
    rid = out["routes"][0]["route_id"]
    return rid, tools.ROUTES[rid]


def export(rid, record):
    gpx.approve(rid, record)
    return ET.fromstring(gpx.to_gpx(rid, record).split("\n", 1)[1])


def test_export_is_refused_until_the_rider_approves(fakes):
    rid, record = plan("A", "B")
    with pytest.raises(gpx.NotApproved, match="approve"):
        gpx.to_gpx(rid, record)


def test_ride_track_has_every_point_with_elevation(fakes):
    rid, record = plan("Smith & Wesson Plaza", "B")  # "&" must come out escaped and parse back intact
    root = export(rid, record)
    assert root.tag == f"{{{gpx.NS}}}gpx" and root.get("version") == "1.1"
    [trk] = root.findall("g:trk", NS)
    assert trk.find("g:type", NS).text == "cycling"
    pts = trk.findall("g:trkseg/g:trkpt", NS)
    assert len(pts) == len(record["analysis"].points)
    assert all(p.find("g:ele", NS) is not None for p in pts)
    assert "Smith & Wesson Plaza" in root.find("g:metadata/g:name", NS).text


def test_waypoints_mark_start_destination_and_turns(fakes):
    rid, record = plan("A", "B", waypoints=["Coffee"])
    root = export(rid, record)
    names = [w.find("g:name", NS).text for w in root.findall("g:wpt", NS)]
    assert names[:3] == ["Start", "Stop", "Destination"]
    turns = [w for w in root.findall("g:wpt", NS) if w.find("g:type", NS).text == "turn"]
    assert len(turns) == len(record["route"]["steps"])
    assert turns[1].find("g:desc", NS).text.startswith("Turn right")  # the cue sheet's wording


def test_citi_bike_trip_adds_the_dock_and_a_walking_track(docks):
    rid, record = plan("A", "B", use_bike_share=True)
    root = export(rid, record)
    kinds = [t.find("g:type", NS).text for t in root.findall("g:trk", NS)]
    assert kinds == ["cycling", "walking"]
    docks_ = [w for w in root.findall("g:wpt", NS) if w.find("g:type", NS).text == "citi bike dock"]
    assert [d.find("g:desc", NS).text for d in docks_] == ["Citi Bike dock: Roomy"]


def test_approval_carries_the_warnings_into_the_file(fakes):
    fakes["segments"] = [(200, 0), (150, 8), (200, 0)]  # a long climb over the default 5% limit
    fakes["bridges"] = [{"name": "Test Bridge", "start": 10, "end": 40, "deck_coverage": 0.0}]
    rid, record = plan("A", "B")
    warned = gpx.warnings(record)
    assert any("more than about 100 m" in w for w in warned) and any("Test Bridge" in w for w in warned)
    root = export(rid, record)
    desc = root.find("g:metadata/g:desc", NS).text
    assert "approved by the rider" in desc and "Test Bridge" in desc


def test_a_flat_own_bike_route_has_no_warnings(fakes):
    _, record = plan("A", "B")
    assert gpx.warnings(record) == []


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    from fastapi.testclient import TestClient
    import app
    return TestClient(app.app)


def test_endpoints_enforce_the_gate(fakes, client):
    fakes["segments"] = [(200, 0), (150, 8), (200, 0)]
    rid, _ = plan("A", "B")
    route = client.get(f"/routes/{rid}").json()["properties"]["approval"]
    assert route["approved"] is None and route["warnings"]
    assert client.get(f"/routes/{rid}/gpx").status_code == 403
    approved = client.post(f"/routes/{rid}/approve").json()
    assert approved["status"] == "approved" and approved["warnings"] == route["warnings"]
    res = client.get(f"/routes/{rid}/gpx")
    assert res.status_code == 200 and res.headers["content-type"].startswith("application/gpx+xml")
    assert f'route-{rid}.gpx' in res.headers["content-disposition"]
    assert client.get(f"/routes/{rid}").json()["properties"]["approval"]["approved"]["approved_at"]
    assert client.get("/routes/nope1234/gpx").status_code == 404
