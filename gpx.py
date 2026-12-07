"""GPX export, gated on the rider's approval. STUB.

GPX is serialization written by code from the stored route geometry, not model output. The
human-in-the-loop step is the gate: a route can only be exported after the rider approves its summary
(POST /routes/{route_id}/approve). The GPX then imports into Strava, Ride with GPS, AllTrails, Garmin,
Komoot, and similar apps.
"""

APPROVED: set[str] = set()  # route_ids the rider approved; in memory, like tools.ROUTES


class NotApproved(Exception):
    """Export was asked for a route the rider has not approved."""


def approve(route_id: str) -> None:
    APPROVED.add(route_id)


def to_gpx(route_id: str, record: dict) -> str:
    """GPX 1.1 track (and cue-sheet waypoints) for an approved route. TODO: write the XML."""
    if route_id not in APPROVED:
        raise NotApproved(f"Route {route_id} has not been approved for export.")
    raise NotImplementedError
