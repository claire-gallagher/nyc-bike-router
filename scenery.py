"""How green a route is, measured from the city's own data.

Three measurements on the route's resampled points (every 5 m):
  trees_per_100m  living trees (NYC Parks Forestry Tree Points) within TREE_M of the route, each tree
                  counted once, per 100 m of riding.
  park_share      share of the ride within PARK_M of a park (NYC Parks Properties).
  greenway_share  share of the ride on a DOT greenway (the bike route map's gwsystem, e.g. the
                  Hudson River Greenway).

index (0-1) combines them for ranking: half tree cover (trees_per_100m / TREES_FULL, capped at 1),
half the share of the ride beside a park or on a greenway (counted once where both). The weights
are a design choice, not a measurement; the three numbers above are what the rider is told.

Data is prepared by scripts/prep_scenery.py. NYC only: another city would swap in its own tree and
park layers (or OpenStreetMap's), which isn't built. Missing data is reported as missing.
"""

import json
from pathlib import Path

import numpy as np
import shapely
from shapely import Point, STRtree, prepare
from shapely.geometry import shape

import bike_lanes
from bike_lanes import M_PER_DEG_LAT, M_PER_DEG_LNG, LAT0, LNG0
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
        tree_part = min(out["trees_per_100m"] / TREES_FULL, 1.0)
        out["index"] = round(0.5 * tree_part + 0.5 * _share(either, dist_m), 2)
    else:
        out["missing"] = missing  # no index: a partial one would look like a real measurement
    return out
