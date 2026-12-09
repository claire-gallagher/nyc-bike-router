"""Turning what a rider types into coordinates, anywhere in the five boroughs.

In order: NYC Geoclient (addresses and intersections), then Pelias (landmarks, venues, streets).
Carried over from Project 1 (rollerblade-router), minus its Central Park skating gazetteer.
"""

import functools
import re

import geoclient
import stadia
from stadia import MapsError

LATLNG = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")

# Where routes can be planned: the five boroughs' bounding box (matches scripts/prep_elevation.py BBOX).
# It is a rectangle, so it reaches into New Jersey and Westchester; Pelias results are also filtered
# to region NY in stadia.py. TODO: test against the borough boundaries instead.
SERVICE_AREA = {"min_lng": -74.27, "min_lat": 40.49, "max_lng": -73.68, "max_lat": 40.92}

# Pelias layers that are whole areas. Their point is just the area's center ("Union Square, Manhattan"
# once resolved to the middle of Manhattan, in Central Park), so they are never used as a place.
# A neighbourhood is allowed only when the model picks it from find_place, where it is labeled.
COARSE = {"country", "macroregion", "region", "macrocounty", "county", "localadmin", "locality", "borough", "macrohood"}
AREA = {"neighbourhood"}

# Trailing parts that only say "New York". Pelias matches worse with them, so they're dropped.
CITY_PARTS = {"new york", "new york city", "nyc", "ny", "usa", "us"}


def clean_query(query: str) -> str:
    """Drop trailing city parts, keeping a ZIP code: 'Pier 25, New York, NY 10013' -> 'Pier 25 10013'."""
    parts = [p.strip() for p in query.split(",")]
    zip_code = ""
    while len(parts) > 1:
        m = re.fullmatch(r"(.*?)\s*(\d{5})?", parts[-1])
        rest, z = m[1].lower(), m[2]
        if rest and rest not in CITY_PARTS:
            break
        zip_code = zip_code or (z or "")
        parts.pop()
    return " ".join([", ".join(parts), zip_code]).strip()


def _pelias(text: str, limit: int) -> list[dict]:
    # Ask for extra: some may fall outside the service area and be dropped.
    return [
        {"name": p["label"] or p["name"], "lat": p["lat"], "lng": p["lng"], "type": p["layer"],
         "source": "OpenStreetMap (Pelias)"}
        for p in stadia.search_places(text, limit=limit + 5)
    ]


def _geoclient(text: str) -> list[dict]:
    try:
        return geoclient.search(text)
    except geoclient.GeoclientError:
        return []  # Pelias still answers most queries


def find_places(query: str, limit: int = 5) -> list[dict]:
    """Candidates for a place from every source, best first: {name, lat, lng, type, source}.

    Geoclient's address and intersection matches come first (exact when they exist), then Pelias's
    landmarks, venues, and streets.
    """
    text = clean_query(query)
    candidates = _geoclient(text) + [c for c in _pelias(text, limit) if c["type"] not in COARSE]
    for c in candidates:
        if c["type"] in AREA:
            c["note"] = "a whole neighborhood: this is its center point, not a specific place"
    return [c for c in candidates if in_service_area(c["lat"], c["lng"])][:limit]


# Names of places find_place returned, by the "lat,lng" it gave the model to use: so a stop passed
# back as coordinates still shows on the map as "Think Coffee", not as a pair of numbers.
_NAMED: dict[str, str] = {}
_STOPS: set[str] = set()  # the ones found as stops on the way (coffee), not steering points


def remember_name(lat: float, lng: float, name: str, stop: bool = False) -> str:
    key = f"{lat:.6f},{lng:.6f}"
    _NAMED[key] = name.split(",")[0]
    if stop:
        _STOPS.add(key)
    return key


STOP_SEARCH_SIZE = 25  # venues fetched around the route before ranking by distance from it
STOP_REACH_M = 600  # how far from the route a stop is looked for


def find_stops_on_the_way(query: str, origin: str, destination: str, route_points=None, limit: int = 5) -> list[dict]:
    """Venues matching query (e.g. "coffee") along a ride, closest to it first.

    route_points: the (lat, lng) points of the route the rider would take without the stop. Each
    venue gets off_route_m, its distance from that line. Without a route, the straight line from
    origin to destination stands in for it.
    """
    from shapely.geometry import LineString, Point

    from bike_lanes import to_xy
    from grade import haversine_m

    o, d = resolve(origin), resolve(destination)
    line_pts = list(route_points) if route_points and len(route_points) > 1 else [(o["lat"], o["lng"]), (d["lat"], d["lng"])]
    line = LineString([to_xy(*p) for p in line_pts])
    lats, lngs = [p[0] for p in line_pts], [p[1] for p in line_pts]
    mid = ((min(lats) + max(lats)) / 2, (min(lngs) + max(lngs)) / 2)
    reach = max(haversine_m(mid, p) for p in line_pts) + STOP_REACH_M
    found = stadia.search_places(clean_query(query), limit=STOP_SEARCH_SIZE, near=(*mid, reach / 1000))
    out = []
    for p in found:
        if p["layer"] != "venue" or not in_service_area(p["lat"], p["lng"]):
            continue
        off = line.distance(Point(*to_xy(p["lat"], p["lng"])))
        if off <= STOP_REACH_M:
            out.append({"name": p["label"] or p["name"], "lat": p["lat"], "lng": p["lng"], "type": "venue",
                        "source": "OpenStreetMap (Pelias)", "off_route_m": round(off)})
    return sorted(out, key=lambda c: c["off_route_m"])[:limit]


@functools.lru_cache(maxsize=1024)
def _first_hit(text: str) -> tuple | None:
    """The best match for a cleaned query, asking each source in turn and stopping at the first hit.

    Cached: the agent often re-plans with the same start and end.
    """
    for source in (_geoclient, lambda t: _pelias(t, 1)):
        hits = [c for c in source(text) if in_service_area(c["lat"], c["lng"])
                and c.get("type") not in COARSE | AREA]
        if hits:
            return hits[0]["name"], hits[0]["lat"], hits[0]["lng"]
    return None


def in_service_area(lat: float, lng: float) -> bool:
    a = SERVICE_AREA
    return a["min_lat"] <= lat <= a["max_lat"] and a["min_lng"] <= lng <= a["max_lng"]


def resolve(place: str) -> dict:
    """A place string ('lat,lng', address, intersection, or landmark) as {name, lat, lng}: the top candidate."""
    m = LATLNG.match(place)
    if m:
        lat, lng = float(m[1]), float(m[2])
        if not in_service_area(lat, lng):
            raise MapsError(f"{place} is outside the area this router covers (the five boroughs of New York City).")
        key = f"{lat:.6f},{lng:.6f}"
        return {"name": _NAMED.get(key, place.strip()), "lat": lat, "lng": lng,
                **({"kind": "stop"} if key in _STOPS else {})}
    found = _first_hit(clean_query(place))
    if not found:
        raise MapsError(
            f"Could not find '{place}' in New York City. Call find_place to look it up, or use the place's "
            "official name, a street address, or an intersection like 'Riverside Dr & W 96 St'."
        )
    name, lat, lng = found
    return {"name": name, "lat": lat, "lng": lng}
