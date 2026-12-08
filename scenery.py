"""How green a route is, measured from the city's own data.

Three measurements on the route's resampled points (every 5 m):
  trees_per_100m  living trees (NYC Parks Forestry Tree Points) within TREE_M of the route, each tree
                  counted once, per 100 m of riding.
  park_share      share of the ride within PARK_M of a park (NYC Parks Properties).
  greenway_share  share of the ride on a DOT greenway (the bike route map's gwsystem, e.g. the
                  Hudson River Greenway).

index (0-1) combines them for ranking: half tree cover, half the share of the ride beside a park or
on a greenway (counted once where both). Tree cover counts park and greenway stretches as fully
green and judges the rest by street-tree density (/ TREES_FULL, capped at 1), because the inventory
is of street trees and shows almost none inside big parks. The weights
are a design choice, not a measurement; the three numbers above are what the rider is told.

Data is prepared by scripts/prep_scenery.py. NYC only: another city would swap in its own tree and
park layers (or OpenStreetMap's), which isn't built. Missing data is reported as missing.
"""

import json
import math
from pathlib import Path

import numpy as np
import shapely
import shapely.affinity
from shapely import Point, STRtree, prepare
from shapely.ops import nearest_points
from shapely.geometry import shape

import bike_lanes
from bike_lanes import M_PER_DEG_LAT, M_PER_DEG_LNG, LAT0, LNG0, to_latlng, to_xy
from settings import DATA_DIR

TREES_PATH = DATA_DIR / "trees_nyc.npz"
PARKS_PATH = DATA_DIR / "parks_nyc.geojson"
TREE_M = 15  # a tree this close to the route lines it (sidewalk trees on either side of most streets)
PARK_M = 15  # this close to a park counts as riding beside it (the street along its edge)
TREES_FULL = 15  # trees per 100 m that count as fully tree-lined: both sidewalks planted every ~13 m
CELL_M = TREE_M  # tree grid cell size: every tree within TREE_M is in a point's cell or a neighbor


def _xy(lat, lng):
    """Vectorized bike_lanes.to_xy: the same local meters projection."""
    return (np.asarray(lng, np.float64) - LNG0) * M_PER_DEG_LNG, (np.asarray(lat, np.float64) - LAT0) * M_PER_DEG_LAT


class Trees:
    """Tree points in a sorted grid: about 20 MB for 1.1 million trees, no spatial library needed."""

    def __init__(self, lat, lng):
        x, y = _xy(lat, lng)
        cx, cy = np.floor(x / CELL_M).astype(np.int64), np.floor(y / CELL_M).astype(np.int64)
        keys = cx * 1_000_003 + cy
        order = np.argsort(keys, kind="stable")
        self.keys, self.x, self.y = keys[order], x[order].astype(np.float32), y[order].astype(np.float32)

    @classmethod
    def from_file(cls, path: Path):
        d = np.load(path)
        return cls(d["lat"], d["lng"])

    def near(self, points: list[tuple[float, float]], radius_m: float = TREE_M) -> set[int]:
        """Indices of the trees within radius_m of any of the points, each tree once."""
        found: set[int] = set()
        if not points:
            return found
        px, py = _xy(*zip(*points))
        for x, y in zip(px, py):
            cx, cy = int(np.floor(x / CELL_M)), int(np.floor(y / CELL_M))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    key = (cx + dx) * 1_000_003 + (cy + dy)
                    lo, hi = np.searchsorted(self.keys, [key, key + 1])
                    if lo == hi:
                        continue
                    d2 = (self.x[lo:hi] - x) ** 2 + (self.y[lo:hi] - y) ** 2
                    found.update((lo + np.flatnonzero(d2 <= radius_m ** 2)).tolist())
        return found


class Parks:
    def __init__(self, features: list[dict]):
        self.names, self.polys = [], []
        for f in features:
            # Projected into the same local meters frame as the route points.
            poly = shapely.transform(shape(f["geometry"]), lambda c: np.column_stack(_xy(c[:, 1], c[:, 0])))
            prepare(poly)
            self.polys.append(poly)
            self.names.append(f["properties"].get("name") or "a park")
        self.tree = STRtree(self.polys)

    @classmethod
    def from_file(cls, path: Path):
        return cls(json.loads(Path(path).read_text())["features"])

    def beside(self, points: list[tuple[float, float]], radius_m: float = PARK_M) -> list[str | None]:
        """The park each route point is in or beside, or None."""
        out: list[str | None] = [None] * len(points)
        if not points:
            return out
        px, py = _xy(*zip(*points))
        for i, j in zip(*self.tree.query([Point(x, y) for x, y in zip(px, py)], predicate="dwithin",
                                         distance=radius_m)):
            out[i] = out[i] or self.names[j]
        return out


_trees: Trees | None = None
_parks: Parks | None = None


def load() -> tuple[Trees | None, Parks | None]:
    """The tree and park layers, loaded on first use; None for any not prepared yet."""
    global _trees, _parks
    if _trees is None and TREES_PATH.exists():
        _trees = Trees.from_file(TREES_PATH)
    if _parks is None and PARKS_PATH.exists():
        _parks = Parks.from_file(PARKS_PATH)
    return _trees, _parks


def _share(flags: list, dist_m: list[float]) -> float:
    """Share of the route's length where flags are truthy (a step counts when both its ends are)."""
    total = dist_m[-1] - dist_m[0] if len(dist_m) > 1 else 0
    if total <= 0:
        return 0.0
    on = sum(dist_m[i + 1] - dist_m[i] for i in range(len(flags) - 1) if flags[i] and flags[i + 1])
    return round(on / total, 2)


def _most_ridden(names: list[str | None], dist_m: list[float], top: int = 3) -> list[str]:
    """The names the route spends the most distance beside, longest first."""
    meters: dict[str, float] = {}
    for i in range(len(names) - 1):
        if names[i] and names[i] == names[i + 1]:
            meters[names[i]] = meters.get(names[i], 0) + dist_m[i + 1] - dist_m[i]
    return [n for n, m in sorted(meters.items(), key=lambda kv: -kv[1]) if m >= 100][:top]


def measure(points: list[tuple[float, float]], dist_m: list[float], trees=None, parks=None, lanes=None) -> dict:
    """Scenery numbers for one route. Layers default to the prepared data; missing ones are reported."""
    if trees is None and parks is None:
        trees, parks = load()
    lanes = lanes if lanes is not None else bike_lanes.load()
    hundred_m = (dist_m[-1] - dist_m[0]) / 100 if len(dist_m) > 1 else 0
    out: dict = {}
    missing = []

    if trees is not None and hundred_m > 0:
        out["trees_per_100m"] = round(len(trees.near(points)) / hundred_m, 1)
    else:
        missing.append("trees")
    park_at = parks.beside(points) if parks is not None else None
    if park_at is not None:
        out["park_share"] = _share(park_at, dist_m)
        out["parks"] = _most_ridden(park_at, dist_m)
    else:
        missing.append("parks")
    green_at = lanes.greenway_at(points) if lanes is not None else None
    if green_at is not None:
        out["greenway_share"] = _share(green_at, dist_m)
        out["greenways"] = _most_ridden(green_at, dist_m)
    else:
        missing.append("greenways")

    if not missing:
        either = [bool(p) or bool(g) for p, g in zip(park_at, green_at)]
        green = _share(either, dist_m)
        # Tree cover counts park and greenway stretches as fully green: the tree inventory covers
        # street trees, so a park's interior (e.g. Central Park) shows almost none. Only the street
        # part of the ride is judged by street-tree density.
        street = [pt for pt, g in zip(points, either) if not g]
        street_100m = hundred_m * (1 - green)
        density = len(trees.near(street)) / street_100m if street and street_100m >= 1 else 0.0
        tree_part = green + (1 - green) * min(density / TREES_FULL, 1.0)
        out["index"] = round(0.5 * tree_part + 0.5 * green, 2)
    else:
        out["missing"] = missing  # no index: a partial one would look like a real measurement
    return out


# --- Green detours ---
# Green detours: routes that go out of their way through a park or along a greenway.
#
# Plain routing only offers a few variations on the most direct path, so ranking them by scenery
# changes little. For a rider who asked for scenery, this looks for green places the ride could pass
# through and plans a route through each:
#
# - The detour budget comes from the speed answer (RiderProfile.max_detour_ratio: 1.5x the direct
#   distance for "I have all day", 1.05x for "running late"). Places outside the ellipse whose foci are
#   the start and end, with that budget as the sum of distances, are out of reach.
# - Candidates are parks of at least MIN_PARK_M2 (NYC Parks properties) and DOT greenways. Each is ridden
#   from its point nearest the start to its point nearest the end, so the green stretch is in the
#   direction of travel. Ones whose green stretch is shorter than MIN_GREEN_M aren't worth a detour.
# - The longest green stretches are tried first. tools.plan_bike_route routes through each as two
#   waypoints, keeps those within the budget by real route length, and ranks them with the rest.
MIN_PARK_M2 = 20_000  # 2 hectares: a pocket park isn't worth a detour
MIN_PARK_HALF_WIDTH_M = 15  # narrower than 30 m is a planted median or a strip, not a park to ride through
INSIDE_M = 60  # the middle waypoint sits this far inside the park (when it is that wide), so the route
               # goes through the park rather than along the street outside its wall
MIN_GREEN_M = 250  # shortest green stretch worth going out of the way for
MIN_TRIP_M = 400  # shorter trips get no detours
MAX_CANDIDATES = 3  # each one costs a routing call and a full analysis


def ellipse(o: tuple[float, float], d: tuple[float, float], budget_m: float):
    """Points p with |p - o| + |p - d| <= budget_m, as a polygon in local meters; None if empty."""
    c = math.dist(o, d) / 2
    a = budget_m / 2
    if a <= c:
        return None
    b = math.sqrt(a * a - c * c)
    circle = Point(0, 0).buffer(1.0, quad_segs=16)
    shape = shapely.affinity.scale(circle, a, b, origin=(0, 0))
    angle = math.degrees(math.atan2(d[1] - o[1], d[0] - o[0]))
    shape = shapely.affinity.rotate(shape, angle, origin=(0, 0))
    return shapely.affinity.translate(shape, (o[0] + d[0]) / 2, (o[1] + d[1]) / 2)


def _through(geom, o, d, budget_m: float) -> tuple | None:
    """(entry, exit, green_m) for riding geom from its point nearest o to its point nearest d, if the
    whole path start -> entry -> exit -> end fits the budget and the green stretch is long enough."""
    entry = nearest_points(geom, Point(o))[0]
    exit_ = nearest_points(geom, Point(d))[0]
    green = entry.distance(exit_)
    if green < MIN_GREEN_M:
        return None
    if Point(o).distance(entry) + green + exit_.distance(Point(d)) > budget_m:
        return None
    return (entry.x, entry.y), (exit_.x, exit_.y), green


def _inside(park, entry, exit_) -> tuple | None:
    """The point well inside the park nearest the middle of entry -> exit, or None if it is too narrow."""
    core = park.buffer(-INSIDE_M)
    if core.is_empty:
        core = park.buffer(-MIN_PARK_HALF_WIDTH_M)
    if core.is_empty:
        return None
    p = nearest_points(core, Point((entry[0] + exit_[0]) / 2, (entry[1] + exit_[1]) / 2))[0]
    return p.x, p.y


def anchors(origin: dict, destination: dict, detour_ratio: float, parks=None, lanes=None,
            limit: int = MAX_CANDIDATES) -> list[dict]:
    """Green places to route through, longest green stretch first: [{kind, name, green_m, waypoints}],
    waypoints as {name, lat, lng}: entry, a point inside (parks only), exit. Empty for short trips or a
    budget with no room."""
    o, d = to_xy(origin["lat"], origin["lng"]), to_xy(destination["lat"], destination["lng"])
    direct = math.dist(o, d)
    if direct < MIN_TRIP_M or detour_ratio <= 1.0:
        return []
    budget = detour_ratio * direct
    area = ellipse(o, d, budget)
    if area is None:
        return []
    found = []
    if parks is not None:
        for j in parks.tree.query(area, predicate="intersects"):
            poly = parks.polys[j]
            if poly.area < MIN_PARK_M2:
                continue
            clip = poly.intersection(area)
            if clip.buffer(-MIN_PARK_HALF_WIDTH_M).is_empty:
                continue
            hit = _through(clip, o, d, budget)
            if hit:
                found.append(("park", parks.names[j], *hit, _inside(clip, hit[0], hit[1])))
    if lanes is not None:
        by_name: dict[str, list] = {}
        for j in lanes.tree.query(area, predicate="intersects"):
            if lanes.greenways[j]:
                by_name.setdefault(lanes.greenways[j], []).append(lanes.lines[j])
        for name, lines in by_name.items():
            hit = _through(shapely.union_all(lines).intersection(area), o, d, budget)
            if hit:
                found.append(("greenway", name, *hit, None))
    found.sort(key=lambda f: -f[4])
    out, seen = [], set()
    for kind, name, entry, exit_, green, middle in found:
        if name in seen:
            continue
        seen.add(name)
        via = [("entry", entry), *([("inside", middle)] if middle else []), ("exit", exit_)]
        out.append({"kind": kind, "name": name, "green_m": round(green),
                    "waypoints": [{"name": f"{name} ({label})", **dict(zip(("lat", "lng"), to_latlng(*xy)))}
                                  for label, xy in via]})
        if len(out) == limit:
            break
    return out
