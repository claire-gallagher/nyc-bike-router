"""Routes the app is compared against, as steps the scorer can read.

plain:  the same routing engine (Stadia's Valhalla, bicycle costing) with its default settings and no
        rider profile: roughly what a generic bike-directions app gives everyone.
google: Google's Routes API, travelMode BICYCLE. Needs GOOGLE_MAPS_API_KEY. Responses are cached
        under evals/cache/ (gitignored): Google's terms limit storing its route content, so only the
        metrics computed from it are committed.

Apple Maps has no public API that returns cycling route geometry, so it isn't compared.
"""

import json
import os
import re
from pathlib import Path

import polyline
import requests

import stadia

CACHE = Path(__file__).with_name("cache")
GOOGLE_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
GOOGLE_FIELDS = ",".join([
    "routes.distanceMeters", "routes.duration",
    "routes.legs.steps.polyline.encodedPolyline", "routes.legs.steps.distanceMeters",
    "routes.legs.steps.navigationInstruction.instructions",
])
# Valhalla's own bicycle defaults (use_roads 0.5, use_hills 0.5): no preference either way.
PLAIN_COSTING = {"use_roads": 0.5, "use_hills": 0.5, "avoid_bad_surfaces": 0.25}


class BaselineUnavailable(Exception):
    """This baseline can't be fetched (no key, no route): the eval reports it as missing."""


def plain(origin: dict, destination: dict) -> dict:
    routes = stadia.compute_bike_routes([origin, destination], alternates=0, **PLAIN_COSTING)
    if not routes:
        raise BaselineUnavailable("no plain route")
    r = routes[0]
    return {"steps": r["steps"], "distance_m": r["distance_m"], "duration_s": r["duration_s"]}


def _street(instruction: str) -> str | None:
    """The street a Google instruction names: 'Turn left onto W 116th St' -> 'W 116th St'."""
    m = re.search(r"\b(?:onto|on|along)\s+(.+?)(?=\s+toward\b|\s*\n|\s+Pass\b|\s+Destination\b|$)", instruction)
    return m.group(1).strip().rstrip(".") if m else None


def parse_google(data: dict) -> dict:
    """The first route of a computeRoutes response, as steps with (lat, lng) points."""
    if not data.get("routes"):
        raise BaselineUnavailable("Google returned no bicycle route")
    route = data["routes"][0]
    steps = []
    for leg in route.get("legs", []):
        for s in leg.get("steps", []):
            points = polyline.decode(s["polyline"]["encodedPolyline"], 5)
            if len(points) < 2:
                continue
            text = s.get("navigationInstruction", {}).get("instructions", "")
            steps.append({"instruction": text, "street": _street(text), "distance_m": s.get("distanceMeters", 0),
                          "points": points})
    if not steps:
        raise BaselineUnavailable("Google's route had no geometry")
    return {"steps": steps, "distance_m": route.get("distanceMeters", 0),
            "duration_s": float(str(route.get("duration", "0s")).rstrip("s") or 0)}


def google(trip_id: str, origin: dict, destination: dict) -> dict:
    path = CACHE / f"google_{trip_id}.json"
    if path.exists():
        return parse_google(json.loads(path.read_text()))
    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not key:
        raise BaselineUnavailable("GOOGLE_MAPS_API_KEY is not set")
    body = {
        "origin": {"location": {"latLng": {"latitude": origin["lat"], "longitude": origin["lng"]}}},
        "destination": {"location": {"latLng": {"latitude": destination["lat"], "longitude": destination["lng"]}}},
        "travelMode": "BICYCLE", "languageCode": "en-US", "units": "METRIC",
    }
    resp = requests.post(GOOGLE_URL, json=body, timeout=30,
                         headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": GOOGLE_FIELDS})
    if not resp.ok:
        raise BaselineUnavailable(f"Google Routes API HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps(data))
    return parse_google(data)
