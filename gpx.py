"""GPX export, gated on the rider's approval (human in the loop).

GPX is serialization written by code from the stored route geometry, not model output. The
human-in-the-loop step is the gate: the page shows the rider the route's warnings (warnings()), and a
route can only be exported after the rider approves it with those warnings in view
(POST /routes/{route_id}/approve). Export before that is refused (403). The approval, and what it
covered, is written into the file.

The file is GPX 1.1: waypoints for the start, each stop, the Citi Bike end dock, the destination and
every turn; the ride as one track with elevations; and the walk from the dock as a second track. It
imports into Strava, Ride with GPS, Komoot, Garmin Connect and similar apps (they have no route-
creation API, so a file is the way in).
"""

import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import tools

APPROVED: dict[str, dict] = {}  # route_id -> what the rider approved, and when; in memory, like tools.ROUTES
NS = "http://www.topografix.com/GPX/1/1"
CREATOR = "NYC Bike Router"


class NotApproved(Exception):
    """Export was asked for a route the rider has not approved."""


def warnings(record: dict) -> list[str]:
    """What the rider should know before taking this route, in plain words: the things the route
    could not avoid or could not measure. Empty when there is nothing to flag."""
    s = record.get("summary", {})
    out = []
    long_climbs = s.get("stretches_over_limits", {}).get("uphill_too_long_to_walk", 0)
    if long_climbs:
        limit = record.get("limits", {}).get("max_uphill_pct")
        out.append(f"{long_climbs} climb(s) steeper than your {limit:g}% limit for more than about 100 m."
                   if limit is not None else f"{long_climbs} climb(s) over your limit for more than about 100 m.")
    estimated = [b["name"] for b in s.get("bridges", []) if b.get("deck_heights") != "lidar"]
    if estimated:
        out.append("Bridge grades are estimated, not measured: " + ", ".join(dict.fromkeys(estimated))
                   + ". A bridge that rises in the middle climbs more than shown.")
    if s.get("no_grade_data"):
        out.append("No elevation data for part of the route: " + "; ".join(s["no_grade_data"]) + ".")
    share = record.get("bike_share") or {}
    if share.get("warning"):
        out.append(share["warning"])
    if share.get("end_dock"):
        out.append("Open dock counts change minute to minute; check the Citi Bike app before you go.")
    return out


def approve(route_id: str, record: dict) -> dict:
    """Record the rider's approval of a route, with the warnings they were shown."""
    APPROVED[route_id] = {"approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          "warnings": warnings(record)}
    return APPROVED[route_id]


def _sub(parent: ET.Element, tag: str, text: str | None = None, **attrs) -> ET.Element:
    el = ET.SubElement(parent, f"{{{NS}}}{tag}", {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = text
    return el


def _wpt(root: ET.Element, lat: float, lng: float, name: str, desc: str | None = None, kind: str | None = None):
    w = _sub(root, "wpt", lat=f"{lat:.6f}", lon=f"{lng:.6f}")
    _sub(w, "name", name)
    if desc:
        _sub(w, "desc", desc)
    if kind:
        _sub(w, "type", kind)


def _track(root: ET.Element, name: str, kind: str, points, elevations=None):
    trk = _sub(root, "trk")
    _sub(trk, "name", name)
    _sub(trk, "type", kind)
    seg = _sub(trk, "trkseg")
    for i, (lat, lng) in enumerate(points):
        pt = _sub(seg, "trkpt", lat=f"{lat:.6f}", lon=f"{lng:.6f}")
        if elevations is not None and elevations[i] is not None:
            _sub(pt, "ele", f"{elevations[i]:.1f}")  # meters, NAVD88 (USGS 3DEP)


def to_gpx(route_id: str, record: dict) -> str:
    """GPX 1.1 for an approved route: stop and turn waypoints, the ride track, the walking leg."""
    if route_id not in APPROVED:
        raise NotApproved(f"Route {route_id} has not been approved. Show the rider its warnings and approve "
                          f"it first (POST /routes/{route_id}/approve).")
    approval = APPROVED[route_id]
    route, a, stops = record["route"], record["analysis"], record["stops"]
    docks, walks = record.get("docks", []), record.get("walks", [])
    title = f"Bike: {stops[0]['name']} to {stops[-1]['name']}"

    ET.register_namespace("", NS)
    root = ET.Element(f"{{{NS}}}gpx", {"version": "1.1", "creator": CREATOR})
    meta = _sub(root, "metadata")
    _sub(meta, "name", title)
    desc = [f"{route.get('description', '')}: {route['distance_m'] / 1609.34:.2f} mi, about "
            f"{round(route['duration_s'] / 60)} min riding. Route {route_id}, approved by the rider at "
            f"{approval['approved_at']}."]
    desc += [f"Warning: {w}" for w in approval["warnings"]]
    _sub(meta, "desc", " ".join(desc))
    _sub(meta, "time", approval["approved_at"])

    _wpt(root, stops[0]["lat"], stops[0]["lng"], "Start", stops[0]["name"], "start")
    for s in stops[1:-1]:
        _wpt(root, s["lat"], s["lng"], "Stop", s["name"], "stop")
    for d in docks:
        _wpt(root, d["lat"], d["lng"], "Dock here", d["name"], "citi bike dock")
    _wpt(root, stops[-1]["lat"], stops[-1]["lng"], "Destination", stops[-1]["name"], "destination")
    for step, cue in zip(route["steps"], tools.cue_sheet(route["steps"])):
        if step.get("points"):
            lat, lng = step["points"][0]
            _wpt(root, lat, lng, cue["instruction"][:40], cue["instruction"], "turn")

    _track(root, title, "cycling", a.points, a.elevations)
    for w in walks:
        _track(root, "Walk from the dock to the destination", "walking", w["points"])

    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"
