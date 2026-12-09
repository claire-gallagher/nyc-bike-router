"""The planner agent's tools. Each returns a JSON string written for the model to read.

Carried over from Project 1 (rollerblade-router): plan_skate_route became plan_bike_route, and the
Manhattan skate-loop catalog was dropped. The critic (route_agents/critic.py) reads the same ROUTES
records to check the planner's pick.

Route geometry and per-point grades stay server-side in ROUTES, keyed by route_id; the model gets
compact summaries. The frontend fetches geometry from GET /routes/{route_id}.
"""

import json
import re
from contextvars import ContextVar
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import shapely

import bike_lanes
import bridges
import citibike
import grade
import osm_lanes
import places
import scenery
import stadia
from stadia import MapsError

# The rider's survey profile for the request being served (set by app.py), or None. Tools fall back
# to it for anything the model leaves out, so the survey is enforced even if the model forgets it.
PROFILE: ContextVar = ContextVar("rider_profile", default=None)

ROUTES: OrderedDict[str, dict] = OrderedDict()  # route_id -> everything about one planned route
MAX_ROUTES = 300  # in memory only; oldest dropped first
_routes_lock = threading.Lock()  # tool calls in one model turn run in parallel threads
M_PER_MILE = 1609.34


def _error(message: str) -> str:
    return json.dumps({"error": message})


def _miles(m: float) -> float:
    return round(m / M_PER_MILE, 2)


def _store(record: dict) -> str:
    route_id = uuid.uuid4().hex[:8]
    with _routes_lock:
        ROUTES[route_id] = record
        while len(ROUTES) > MAX_ROUTES:
            ROUTES.popitem(last=False)
    return route_id


def cue_sheet(steps: list[dict]) -> list[dict]:
    """Turn-by-turn steps for the rider. Unnamed ones ('Turn right.') say which street comes next."""
    out = []
    for i, s in enumerate(steps):
        text = s["instruction"]
        if not s["street"]:
            following = next((t["street"] for t in steps[i + 1:] if t["street"]), None)
            if following:
                text = f"{text.rstrip('.')} (path toward {following})."
        out.append({"instruction": text, "miles": _miles(s["distance_m"])})
    return out


def _stretch_summary(s: grade.Stretch, tiers: list[str], dist_m: list[float]) -> dict:
    between = " and ".join(n for n in (s.prev_street, s.next_street) if n)
    return {
        "street": s.street,
        "between": between or None,
        "max_grade_pct": s.max_grade_pct,
        "sustained_grade_pct": s.sustained_grade_pct,
        "length_m": round(s.length_m),
        "elevation_change_m": s.elevation_change_m,
        "at_mile": _miles(s.start_m),
        "bike_facility": bike_lanes.tier_between(tiers, dist_m, s.start_m, s.end_m),
        "walkable_climb": grade.is_walkable_climb(s),
        "possible_artifact": s.possible_artifact,
    }


def plan_bike_route(
    origin: str,
    destination: str,
    waypoints: list[str] | None = None,
    max_uphill_pct: float | None = None,
    avoid: list[str] | None = None,
    use_bike_share: bool | None = None,
) -> str:
    """Plan bike routes between places and check every stretch's grade and bike-lane coverage.

    Returns up to 3 routes (fewer when waypoints are given), best first. Each has a route_id for
    get_grade_details, its distance and time, the share on protected bike lanes, the steepest climb,
    climbs over the limits, a verdict for each survey elevation score (1 = flat only, 5 = any hills),
    and scenery: street trees per 100 m, the share beside parks and on greenways, which ones, and a
    0-1 index combining them. For a rider who asked for scenery (survey 4-5), routes that detour
    through a park or along a greenway are added (green_detour names it), as long as they stay
    within the rider's detour allowance; extra_miles_vs_shortest says what each detour costs.
    For a loop, pass the same place as origin and destination and add waypoints. For an out-and-back,
    use one waypoint at the turnaround.

    Args:
        origin: Where the ride starts: an address with house number ("2 Broadway"), an intersection
            ("Riverside Dr & W 96 St"), a landmark's official name ("The Battery"), or "lat,lng" from
            find_place.
        destination: Where the ride ends, in the same forms as origin.
        waypoints: Places to pass through in order, in the same forms. Use these to steer around a
            hill or onto a protected lane.
        max_uphill_pct: Steepest climb the rider accepts, in percent. Leave it out to use the rider's
            survey profile; pass it only when the rider asks for something different in the chat.
        avoid: Corridor names the rider wants to stay off, as NYC DOT names them, e.g.
            ["Hudson River Greenway"]. Each route reports how many miles it still uses them; steer
            off with waypoints on a parallel street.
        use_bike_share: True when the rider is taking a Citi Bike. Leave it out to use the survey. The rider
            picks up a bike near the start in the Citi Bike app, so the ride starts at origin; it
            ends at a dock near the destination with open slots, then a walking leg. bike_share
            reports that dock, backups, and live counts.
    """
    waypoints, avoid = waypoints or [], avoid or []
    profile = PROFILE.get()
    if max_uphill_pct is None:
        max_uphill_pct = profile.max_uphill_pct if profile else DEFAULT_MAX_UPHILL_PCT
    if use_bike_share is None:
        use_bike_share = profile.use_bike_share if profile else False
    costing = profile.costing() if profile else {"use_hills": 0.0 if max_uphill_pct <= 5 else 0.3}
    try:
        stops = [places.resolve(p) for p in (origin, *waypoints, destination)]
    except MapsError as e:
        return _error(str(e))

    ride_stops, walks, docks, backup_docks, share_info = stops, [], [], [], None
    if use_bike_share:
        legs = _end_dock_leg(stops[-1])
        if isinstance(legs, str):
            return _error(legs)
        end_dock, walks, share_info = legs
        ride_stops, docks = [*stops[:-1], end_dock], [end_dock]
        backup_docks = share_info.pop("_backup_docks", [])

    lanes = bike_lanes.load()
    try:
        routes = stadia.compute_bike_routes(ride_stops, **costing, alternates=0 if waypoints else 2)
    except MapsError as e:
        return _error(str(e))
    if not routes:
        names = " to ".join(p["name"] for p in stops)
        return _error(f"No bikeable route found from {names}. Check the places with find_place, or try nearby ones.")
    shortest = min(r["distance_m"] for r in routes)
    if profile and profile.scenery_weight > 0.5 and not waypoints:
        routes += _green_detours(ride_stops[0], ride_stops[-1], costing, profile.max_detour_ratio)
    if profile:  # the speed answer's promise: nothing longer than the detour allowance
        routes = [r for r in routes if r["distance_m"] <= profile.max_detour_ratio * shortest
                  or r["distance_m"] == shortest]

    results = []
    batch = uuid.uuid4().hex[:8]  # routes from this one call, so the critic can compare alternatives
    for r in routes:
        a = grade.analyze_route(r["steps"])
        tiers = lanes.match(a.points) if lanes else ["none"] * len(a.points)
        tiers, lane_sources = osm_lanes.fill(a.points, tiers)
        stretches = grade.find_stretches(a, max_uphill_pct)
        real = [s for s in stretches if not s.possible_artifact]
        blocking = [s for s in real if not grade.is_walkable_climb(s)]
        gaps = grade.data_gaps(a)
        meets = False if blocking else "unknown" if gaps else True
        up = grade.steepest_climb(a, max_uphill_pct)
        on_avoided = lanes.miles_on(avoid, a.points, a.dist_m) if (lanes and avoid) else 0.0
        green = scenery.measure(a.points, a.dist_m, lanes=lanes)

        route_id = _store({
            "route": r, "analysis": a, "tiers": tiers, "stops": stops, "walks": walks, "docks": docks,
            "backup_docks": backup_docks, "limits": {"max_uphill_pct": max_uphill_pct}, "bike_share": share_info, "batch": batch,
        })
        summary = {
            "route_id": route_id,
            "description": r["description"],
            "miles": _miles(r["distance_m"]),
            "minutes": round(r["duration_s"] / 60),
            **({"total_minutes_with_walking": round((r["duration_s"] + sum(w["duration_s"] for w in walks)) / 60)}
               if walks else {}),
            "bike_facilities": bike_lanes.shares(tiers, a.dist_m),
            "lane_data_sources": sorted({s for s in lane_sources if s}) or ["none matched"],
            "steepest_climb": {"grade_pct": up[0], "street": up[1]},
            "stretches_over_limits": {
                "uphill_too_long_to_walk": len(blocking),
                "short_climbs_to_walk": len(real) - len(blocking),
            },
            "meets_limits": meets,
            "suitable_for_elevation_score": {str(s): v["verdict"] for s, v in grade.suitability(a).items()},
            "streets_in_order": list(dict.fromkeys(s["street"] for s in r["steps"] if s["street"])),
            "scenery": green,
        }
        if r["distance_m"] - shortest > 80:
            summary["extra_miles_vs_shortest"] = _miles(r["distance_m"] - shortest)
        if r.get("green_detour"):
            summary["green_detour"] = r["green_detour"]
        if stretches and len(real) < len(stretches):
            summary["possible_artifacts"] = len(stretches) - len(real)
        crossed = [{"name": b["name"] or "unnamed bridge", "at_mile": _miles(a.dist_m[b["start"]]),
                    "length_m": round(a.dist_m[b["end"]] - a.dist_m[b["start"]]),
                    "deck_heights": ("lidar" if b["deck_coverage"] >= bridges.LIDAR_COVERAGE
                                     else "estimated: straight ramp" if b["deck_coverage"] == 0
                                     else f"partly lidar ({b['deck_coverage']:.0%})")}
                   for b in bridges.crossings(a.points)]
        if crossed:
            summary["bridges"] = crossed
        if gaps:
            summary["no_grade_data"] = [f"{g['streets'][0]} (mile {_miles(g['start_m'])}-{_miles(g['end_m'])})" for g in gaps]
        if avoid:
            summary["miles_on_avoided_corridors"] = on_avoided
        ROUTES[route_id]["summary"] = summary  # what the planner saw: the critic checks the reply against it
        results.append(summary)

    # Best first: meets the limits, then more protected lane (plus a scenery bonus for riders who
    # asked for it), then shorter.
    bonus = scenery_bonus(profile)
    results.sort(key=lambda s: (s["meets_limits"] is not True,
                                -(s["bike_facilities"].get("protected", 0) + bonus * s["scenery"].get("index", 0)),
                                s["miles"]))
    results = _distinct(results, MAX_RETURNED)
    out = {
        "resolved_places": [p["name"] for p in stops],
        **({"bike_share": share_info} if share_info else {}),
        "limits": {"max_uphill_pct": max_uphill_pct},
        "routes": results,
    }
    if all(s["meets_limits"] is not True for s in results):
        worst = results[0]["steepest_climb"]
        out["note"] = (f"No route meets the limits (e.g. a {worst['grade_pct']}% climb on {worst['street']}). "
                       "Call get_grade_details on the best route_id and add a waypoint to steer around the problem stretch.")
    if any(b["deck_heights"] != "lidar" for s in results for b in s.get("bridges", [])):
        out["note_bridges"] = ("Some bridges have no LiDAR deck heights (see bridges[].deck_heights), so their grade is "
                               "estimated as a straight ramp between the ends. A long bridge that rises toward the "
                               "middle climbs more than shown: tell the rider which bridges those are.")
    if avoid and any(s["miles_on_avoided_corridors"] > 0.1 for s in results):
        out["note_avoid"] = ("Some routes use the avoided corridors (see miles_on_avoided_corridors). "
                             "Add waypoints on a parallel street to stay off them.")
    return json.dumps(out)


MAX_RETURNED = 4  # routes shown to the planner: the direct ones plus green detours, best first
SAME_ROUTE_SHARE = 0.85  # a route this much within SAME_ROUTE_M of a better one adds no real choice
SAME_ROUTE_M = 25


def _distinct(results: list[dict], n: int) -> list[dict]:
    """The first n results in order, skipping any that mostly retrace a better one already kept."""
    kept, shapes = [], []
    for s in results:
        pts = [bike_lanes.to_xy(lat, lng) for lat, lng in ROUTES[s["route_id"]]["analysis"].points]
        if len(pts) < 2:
            continue
        line = shapely.LineString(pts)
        if any(shapely.contains_xy(k, *zip(*pts)).mean() >= SAME_ROUTE_SHARE for k in shapes):
            continue
        kept.append(s)
        shapes.append(line.buffer(SAME_ROUTE_M))
        if len(kept) == n:
            break
    return kept


def _green_detours(start: dict, end: dict, costing: dict, detour_ratio: float) -> list[dict]:
    """Routes through the parks and greenways scenery.anchors finds within the detour allowance, each
    tagged with green_detour. Ones that can't be routed are skipped."""
    _, parks = scenery.load()
    found = scenery.anchors(start, end, detour_ratio, parks, bike_lanes.load())

    def route(a):
        try:
            rs = stadia.compute_bike_routes([start, *a["waypoints"], end], alternates=0, **costing)
        except MapsError:
            return None
        if not rs:
            return None
        return {**rs[0], "green_detour": {"through": a["name"], "kind": a["kind"]}}

    with ThreadPoolExecutor(max(1, len(found))) as pool:
        return [r for r in pool.map(route, found) if r]


def scenery_bonus(profile) -> float:
    """How much a route's scenery index adds to its protected-lane share when ranking: nothing for a
    scenery score of 3 or less (weight <= 0.5), up to 1.0 at 5. It never outranks the climb limit."""
    return max(0.0, (profile.scenery_weight - 0.5) * 2) if profile else 0.0


DEFAULT_MAX_UPHILL_PCT = 5  # no survey: hills score 2, a cautious default for a new rider
MIN_OPEN_DOCKS = 3  # prefer end docks with at least this many open slots: one open slot now may be gone on arrival


def _end_dock_leg(destination: dict):
    """(end dock, walking leg, report) for a Citi Bike trip, or an error message for the model.

    Only the end dock is planned: riders unlocking a bike see where bikes are in the Citi Bike app,
    but not where they will be able to dock at the other end.
    """
    try:
        ends = citibike.nearest_with_docks(destination["lat"], destination["lng"], limit=10)
    except citibike.CitiBikeError as e:
        return str(e)
    if not ends:
        return (f"No Citi Bike dock with an open slot within {citibike.MAX_WALK_M} m of {destination['name']}. "
                "Citi Bike does not serve Staten Island or parts of the outer boroughs. Ask the rider whether to "
                "plan for their own bike (use_bike_share=false) or end somewhere else.")
    roomy = [d for d in ends if d["docks"] >= MIN_OPEN_DOCKS]
    ranked = roomy + [d for d in ends if d not in roomy]  # nearest roomy dock first, then nearly full ones
    end = ranked[0]
    dock = {"name": f"Citi Bike dock: {end['name']}", "lat": end["lat"], "lng": end["lng"], "open_docks": end["docks"]}
    try:
        w = stadia.compute_walk(dock, destination)
    except MapsError as e:
        return str(e)
    walk = {"kind": "from_end_dock", "distance_m": w["distance_m"], "duration_s": w["duration_s"],
            "points": [p for step in w["steps"] for p in step["points"]]}
    report = {
        "end_dock": {"name": end["name"], "open_docks": end["docks"],
                     "walk_m": walk["distance_m"], "walk_minutes": round(walk["duration_s"] / 60)},
        "backup_end_docks": [f"{d['name']} ({d['docks']} open, {d['straight_m']} m from the destination)"
                             for d in ranked[1:3]],
        "as_of": end["as_of"],
        "note": ("The ride starts at the origin: the rider picks up a bike there in the Citi Bike app. Open-slot "
                 "counts are live and change minute to minute; if the end dock fills up, use a backup dock."),
    }
    # For the map: the backups as points, not just text.
    report["_backup_docks"] = [{"name": d["name"], "lat": d["lat"], "lng": d["lng"], "open_docks": d["docks"]}
                               for d in ranked[1:3]]
    if end["docks"] < MIN_OPEN_DOCKS:
        report["warning"] = f"Every dock in reach is nearly full; {end['name']} has only {end['docks']} open."
    return dock, [walk], report


def get_grade_details(route_id: str) -> str:
    """The steep stretches of a planned route, to decide where a detour waypoint would help.

    Lists every stretch over the route's limits (or the steepest few if none are), with the street,
    the streets before and after it, how steep and long it is, and what bike facility it is on.

    Args:
        route_id: A route_id returned by plan_bike_route in this conversation.
    """
    record = ROUTES.get(route_id)
    if not record:
        return _error(f"route_id {route_id} not found. Call plan_bike_route first.")
    a, tiers, limits = record["analysis"], record["tiers"], record["limits"]
    stretches = grade.find_stretches(a, limits["max_uphill_pct"])
    over_limits = bool(stretches)
    if not stretches:
        stretches = sorted(grade.find_stretches(a, 1.5), key=lambda s: -s.max_grade_pct)[:3]
    return json.dumps({
        "route_id": route_id,
        "limits": limits,
        "showing": "stretches over the limits" if over_limits else "no stretch is over the limits; these are the steepest",
        "stretches": [_stretch_summary(s, tiers, a.dist_m) for s in stretches],
        "cue_sheet": cue_sheet(record["route"]["steps"]),
    })


def _route_without_stop(origin: str, destination: str) -> list[tuple[float, float]] | None:
    """The points of the route this rider would take from origin to destination with no stop, or None
    if it can't be planned (the stop search then measures from the straight line instead)."""
    profile = PROFILE.get()
    costing = profile.costing() if profile else {"use_hills": 0.3}
    try:
        ends = [places.resolve(origin), places.resolve(destination)]
        routes = stadia.compute_bike_routes(ends, **costing, alternates=0)
    except MapsError:
        return None
    return [pt for step in routes[0]["steps"] for pt in step["points"]] if routes else None


def find_place(query: str, on_the_way_from: str = "", on_the_way_to: str = "") -> str:
    """Look up a place in New York City and get candidates to use as an origin, destination, or waypoint.

    Use this when a place name is ambiguous or plan_bike_route could not find it. Pass a landmark's
    official name without the city ("General Grant National Memorial", not "Grant's Tomb, NYC"), a
    street address with house number and borough, or an intersection ("Broadway & W 110 St, Manhattan").

    For a stop on the way (coffee, lunch, a restroom), pass just the kind of place as query ("coffee")
    and the trip's origin and destination as on_the_way_from and on_the_way_to: the route is planned
    once without the stop and you get real venues closest to it first (off_route_m, meters from the
    route). Use the first unless the rider asked for a particular one; don't add cross streets.

    Args:
        query: The place to look up, or the kind of stop ("coffee").
        on_the_way_from: For a stop: the trip's origin, as passed to plan_bike_route.
        on_the_way_to: For a stop: the trip's destination.
    """
    # Only a kind of place is searched along the trip: an address or intersection is looked up as usual.
    on_the_way = bool(on_the_way_from and on_the_way_to) and "&" not in query and not re.search(r"\d", query)
    try:
        found = (places.find_stops_on_the_way(query, on_the_way_from, on_the_way_to,
                                              _route_without_stop(on_the_way_from, on_the_way_to))
                 if on_the_way else places.find_places(query))
    except MapsError as e:
        return _error(str(e))
    if not found:
        if on_the_way:
            return _error(f"No '{query}' found near the trip. Try a broader kind of place ('cafe' for "
                          "'espresso bar'), or plan without the stop and tell the rider.")
        return _error(f"Nothing found for '{query}' in New York City. Try the official name, a street address with borough, or an intersection.")
    return json.dumps({"candidates": [
        {"name": c["name"], "type": c["type"], "source": c["source"],
         "use_as": places.remember_name(c["lat"], c["lng"], c["name"], stop=on_the_way),
         **({"off_route_m": c["off_route_m"]} if "off_route_m" in c else {}),
         **({"note": c["note"]} if c.get("note") else {})}
        for c in found
    ]})


def route_geojson(route_id: str) -> dict | None:
    """A planned route as GeoJSON for the map: one feature per run of similar grade and lane type.

    "over_up" marks the same climbs the tools report as over the limits, so the
    map and the chat agree; "artifact" marks likely bridge or overpass readings. properties.steep_spots
    lists those stretches, with which way each one slopes and where it is.
    """
    record = ROUTES.get(route_id)
    if not record:
        return None
    a, tiers, limits = record["analysis"], record["tiers"], record["limits"]
    stretches = grade.find_stretches(a, limits["max_uphill_pct"])

    def stretch_at(d: float):
        return next((s for s in stretches if s.start_m <= d <= s.end_m), None)

    features, run = [], None
    for i in range(len(a.points) - 1):
        g, s = a.short_pct[i], stretch_at(a.dist_m[i])
        if s and (s.possible_artifact or s.fails):  # short pitches stay on the color ramp
            cls = "artifact" if s.possible_artifact else "over_up"
        else:
            cls = "nodata" if g is None else "moderate" if g >= 2 else "flat"  # descents count as flat
        # The map colors each run on a continuous ramp: the sustained (30 m) grade to the nearest
        # 0.5%, descents as 0. Runs break where that, the class, or the lane changes.
        sustained = a.long_pct[i] if a.long_pct[i] is not None else g
        ramp = None if sustained is None else round(max(sustained, 0.0) * 2) / 2
        key = (cls, tiers[i], ramp)
        if run is None or run["key"] != key:
            run = {"key": key, "coords": [[a.points[i][1], a.points[i][0]]], "grades": []}
            features.append(run)
        run["coords"].append([a.points[i + 1][1], a.points[i + 1][0]])
        if g is not None:
            run["grades"].append(max(g, 0.0))  # steepest climb in the run

    def where(d: float) -> list[float]:
        i = min(range(len(a.dist_m)), key=lambda k: abs(a.dist_m[k] - d))
        return [round(a.points[i][0], 6), round(a.points[i][1], 6)]

    steep_spots = [
        {**_stretch_summary(s, tiers, a.dist_m), "start": where(s.start_m), "end": where(s.end_m)}
        for s in stretches if not s.possible_artifact
    ]
    return {
        "type": "FeatureCollection",
        "properties": {"limits": limits, "stops": record["stops"], "steep_spots": steep_spots,
                       "walks": [{"kind": w["kind"], "coords": [[lng, lat] for lat, lng in w["points"]]}
                                 for w in record.get("walks", [])],
                       "docks": record.get("docks", []),
                       "backup_docks": record.get("backup_docks", []),
                       "cue_sheet": cue_sheet(record["route"]["steps"])},
        "features": [
            {"type": "Feature", "geometry": {"type": "LineString", "coordinates": f["coords"]},
             "properties": {"grade_class": f["key"][0], "bike_facility": f["key"][1], "grade_pct": f["key"][2],
                            "max_grade_pct": round(max(f["grades"]), 1) if f["grades"] else None}}
            for f in features
        ],
    }
