"""Bridge smoothing for elevation profiles.

Bare-earth elevation models (USGS 3DEP included) remove bridges, so a route over the Brooklyn Bridge
"drops" to the East River and climbs back out. That shows up as a false steep descent and climb.

  1. scripts/prep_bridges.py pulls every LION segment whose roadway type is Bridge (NYC DCP's street
     map; road decks and the bridges' own bike and pedestrian paths) into data/bridges_nyc.geojson.
  2. find_spans() finds the runs of resampled route points that travel along a bridge segment.
  3. smooth_bridges() replaces elevations on each run with a straight line between the elevations
     at the two ends (the abutments).

Known limit: a straight ramp understates big bridges. The East River bridges rise toward midspan, so
their real climb is steeper than the smoothed one. Routes report the bridges they cross
(tools.plan_bike_route) so this is visible rather than hidden.
"""

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from shapely import LineString, Point, STRtree

from bike_lanes import to_xy
from settings import DATA_DIR

BRIDGES_PATH = DATA_DIR / "bridges_nyc.geojson"
MATCH_M = 10  # how far a route point may be from a bridge segment and still be on it
MAX_ANGLE_DEG = 30  # a bridge segment at a sharper angle than this is crossed over or under, not ridden
FILL_GAP_PTS = 4  # join bridge runs separated by this many unmatched points (20 m at 5 m spacing)


class Bridges:
    def __init__(self, path: str | Path):
        data = json.loads(Path(path).read_text())
        self.lines, self.names = [], []
        for f in data["features"]:
            coords = f["geometry"]["coordinates"]
            if len(coords) < 2:
                continue
            self.lines.append(LineString([to_xy(lat, lng) for lng, lat in coords]))
            self.names.append(f["properties"].get("name"))
        self.tree = STRtree(self.lines)

    def matches(self, points: list[tuple[float, float]]) -> list[str | None | bool]:
        """For each point: the bridge's name (or True if unnamed) when riding along a bridge, else False."""
        n = len(points)
        out: list[str | None | bool] = [False] * n
        if n < 2:
            return out
        xy = np.array([to_xy(lat, lng) for lat, lng in points])
        cos_max = math.cos(math.radians(MAX_ANGLE_DEG))
        pt_idx, line_idx = self.tree.query([Point(p) for p in xy], predicate="dwithin", distance=MATCH_M)
        for i, j in zip(pt_idx, line_idx):
            travel = xy[min(i + 1, n - 1)] - xy[max(i - 1, 0)]
            line = self.lines[j]
            s = line.project(Point(xy[i]))
            a, b = line.interpolate(max(s - 2, 0)), line.interpolate(min(s + 2, line.length))
            seg = np.array([b.x - a.x, b.y - a.y])
            norm = np.linalg.norm(travel) * np.linalg.norm(seg)
            # Either direction along the segment counts: bridges are ridden both ways.
            if norm and abs(float(travel @ seg)) / norm >= cos_max:
                if out[i] is False or (out[i] is True and self.names[j]):
                    out[i] = self.names[j] or True
        return out


_bridges: Bridges | None = None


def load() -> Bridges:
    """The bridge segments, loaded on first use. Fails loudly if scripts/prep_bridges.py hasn't been run,
    because without them every river crossing reads as a deep valley."""
    global _bridges
    if _bridges is None:
        if not BRIDGES_PATH.exists():
            raise RuntimeError(f"Bridge data not found at {BRIDGES_PATH}. Run: uv run scripts/prep_bridges.py")
        _bridges = Bridges(BRIDGES_PATH)
    return _bridges


def find_spans(points: list[tuple[float, float]], bridges: Bridges | None = None) -> list[dict]:
    """Runs of points that ride along a bridge: [{"start": i, "end": j, "name": str | None}], in order.

    Runs separated by FILL_GAP_PTS or fewer unmatched points (where two bridge segments meet) are one span.
    """
    hits = (bridges or load()).matches(points)
    spans = []
    for i, h in enumerate(hits):
        if h is False:
            continue
        if spans and i - spans[-1]["end"] <= FILL_GAP_PTS + 1:
            spans[-1]["end"] = i
        else:
            spans.append({"start": i, "end": i, "names": []})
        if isinstance(h, str):
            spans[-1]["names"].append(h)
    for s in spans:
        names = s.pop("names")
        s["name"] = Counter(names).most_common(1)[0][0] if names else None
    return spans


def bridge_mask(points: list[tuple[float, float]], bridges: Bridges | None = None) -> list[bool]:
    """True for each (lat, lng) that sits on a bridge span."""
    mask = [False] * len(points)
    for s in find_spans(points, bridges):
        for k in range(s["start"], s["end"] + 1):
            mask[k] = True
    return mask


def smooth_bridges(elevations: list[float | None], mask: list[bool]) -> list[float | None]:
    """Linear interpolation across each run of bridge points, anchored on the points either side.

    Runs that touch the start or end of the route, or whose anchors have no data, are left as None
    so they show up as gaps rather than invented grades.
    """
    out = list(elevations)
    n = len(out)
    i = 0
    while i < n:
        if not mask[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and mask[j + 1]:
            j += 1
        before, after = i - 1, j + 1
        if before < 0 or after >= n or out[before] is None or out[after] is None:
            for k in range(i, j + 1):
                out[k] = None
        else:
            span = after - before
            for k in range(i, j + 1):
                t = (k - before) / span
                out[k] = out[before] + t * (out[after] - out[before])
        i = j + 1
    return out
