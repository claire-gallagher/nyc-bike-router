"""One scorer for every route in the eval, whoever planned it: this app, plain bike routing, or Google.

Every route goes through the same code the app uses (grade.py on USGS 10 m with LiDAR bridge decks,
NYC DOT lanes, scenery.py), so differences come from the route, not from how it was measured.
"""

import bike_lanes
import bridges
import grade
import osm_lanes
import scenery

CLIMB_STEP_PTS = 5  # total climbing is summed over 25 m steps, so 5 m elevation noise doesn't add up
# Steepness is measured the same way for every route and rider: stretches found at a fixed 3%, so the
# number doesn't move with the rider's limit. "Meets limit" still uses the rider's own limit.
STEEPEST_AT_PCT = 3.0
OVERLAP_M = 20  # a point of one route is "on" another when it is within this distance of it (a street width)


def climb_m(a: grade.RouteAnalysis) -> float:
    """Total ascent in meters, summed over CLIMB_STEP_PTS-point steps. Gaps in elevation are skipped,
    and so are steps touching a possible artifact (steeper than grade.ARTIFACT_PCT: an overpass or
    bridge reading, not a hill a rider climbs)."""
    spikes = [(s.start_m, s.end_m) for s in grade.find_stretches(a, grade.ARTIFACT_PCT) if s.possible_artifact]
    idx = range(0, len(a.elevations), CLIMB_STEP_PTS)
    total = 0.0
    for i, j in zip(idx, idx[1:]):
        z0, z1 = a.elevations[i], a.elevations[j]
        if z0 is None or z1 is None or any(lo <= a.dist_m[j] and a.dist_m[i] <= hi for lo, hi in spikes):
            continue
        total += max(0.0, z1 - z0)
    return round(total, 1)


def score_analysis(a: grade.RouteAnalysis, limit: float, lanes=None) -> dict:
    """Metrics for one analyzed route, judged against a climb limit in percent."""
    tiers = lanes.match(a.points) if lanes else ["none"] * len(a.points)
    tiers, _ = osm_lanes.fill(a.points, tiers)
    shares = bike_lanes.shares(tiers, a.dist_m)
    real = [s for s in grade.find_stretches(a, limit) if not s.possible_artifact]
    too_long = [s for s in real if not grade.is_walkable_climb(s)]
    green = scenery.measure(a.points, a.dist_m, lanes=lanes)
    crossed = bridges.crossings(a.points)
    return {
        "miles": round(a.dist_m[-1] / 1609.34, 2) if a.dist_m else 0.0,
        "steepest_climb_pct": grade.steepest_climb(a, STEEPEST_AT_PCT)[0],
        "climb_m": climb_m(a),
        "long_climbs_over_limit": len(too_long),
        "short_climbs_over_limit": len(real) - len(too_long),
        "meets_limit": not too_long,
        "protected_share": round(shares.get("protected", 0.0), 3),
        "no_lane_share": round(shares.get("none", 0.0), 3),
        "scenery_index": green.get("index"),
        "trees_per_100m": green.get("trees_per_100m"),
        "park_share": green.get("park_share"),
        "greenway_share": green.get("greenway_share"),
        "bridges": len(crossed),
        "no_elevation_data": bool(grade.data_gaps(a)),
    }


def score_steps(steps: list[dict], limit: float, lanes=None) -> dict:
    """score_analysis for a route given as steps (each with points), e.g. from Google."""
    return score_analysis(grade.analyze_route(steps), limit, lanes)


def overlap(points: list[tuple[float, float]], other: list[tuple[float, float]], within_m: float = OVERLAP_M) -> float:
    """Share of a route's length that runs on another route: the share of its resampled points (every
    5 m, so evenly spaced by length) within within_m of the other route's line. Not symmetric."""
    from shapely import STRtree, points as to_points
    from shapely.geometry import LineString

    if len(points) < 2 or len(other) < 2:
        return 0.0
    line = LineString([bike_lanes.to_xy(*p) for p in other])
    pts = to_points([bike_lanes.to_xy(*p) for p in points])
    near = STRtree([line]).query(pts, predicate="dwithin", distance=within_m)[0]
    return round(len(set(near.tolist())) / len(points), 3)
