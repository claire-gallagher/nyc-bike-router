"""Bridge smoothing for elevation profiles.

Bare-earth elevation models (USGS 3DEP included) remove bridges, so a route over the Brooklyn Bridge
"drops" to the East River and climbs back out. That shows up as a false steep descent and climb.

  1. scripts/prep_bridges.py pulls every LION segment whose roadway type is Bridge (NYC DCP's street
     map; road decks and the bridges' own bike and pedestrian paths) into data/bridges_nyc.geojson.
  2. scripts/prep_bridge_decks.py pulls LiDAR deck heights (2017 NYC LiDAR, class 17 "bridge deck")
     along those segments into data/bridge_decks_nyc.npz. Optional: without it, every bridge is a
     straight ramp (step 4) and routes say so.
  3. find_spans() finds the runs of resampled route points that travel along a bridge segment.
  4. smooth_bridges() rebuilds each run's profile through the ground at its two ends and the LiDAR
     deck heights in between, so a river bridge keeps its hump. Where there are no deck heights (a
     lower deck the survey couldn't see, a gap in the data), the profile is a straight line between
     the nearest known heights, and a bridge with none at all becomes a straight ramp.

Routes report each bridge they cross and how much of it has LiDAR deck heights (crossings()).
"""

import json
import logging
import math
from collections import Counter
from pathlib import Path

import numpy as np
import shapely
from shapely import LineString, Point, STRtree

from bike_lanes import to_xy
from settings import DATA_DIR

log = logging.getLogger(__name__)

BRIDGES_PATH = DATA_DIR / "bridges_nyc.geojson"
DECKS_PATH = DATA_DIR / "bridge_decks_nyc.npz"
DECK_MATCH_M = 5  # nearest LiDAR deck cell (2 m grid) must be this close to the route point
DECK_MEDIAN_PTS = 5  # rolling median over this many deck heights, to drop a stray reading from another level
# A run of readings from another level (a tower, a roadway or track beside the path) is too long for
# the median. Deck heights are split into groups wherever neighbors jump more than DECK_STEP_M, and a
# group shorter than DECK_MIN_GROUP_PTS is dropped when the bridge has a longer one: a deck rises
# gradually, so a short group that jumps is another level.
DECK_STEP_M = 1.0
DECK_NEIGHBOR_PTS = 2  # readings this many points apart or closer count as neighbors (10 m at 5 m spacing)
DECK_MIN_GROUP_PTS = 6  # 30 m at 5 m spacing
# What is left can still step between two nearby levels by about a meter (the Williamsburg path runs
# beside roadways and tracks). A deck is a long smooth curve, so the heights are averaged over
# DECK_MEAN_PTS readings: a steady ramp passes through unchanged, a 1 m step becomes a gentle rise.
DECK_MEAN_PTS = 9  # 45 m at 5 m spacing
DECK_GAP_PTS = 4  # readings farther apart than this (20 m) are separate stretches: never averaged together
# Where two levels are both in view (a double-deck bridge, a viaduct over the street, tracks beside
# the path) the readings alternate between them. Each is compared with the local trend, a median over
# DECK_TREND_PTS readings, and dropped if it is more than DECK_STEP_M off: the stretch keeps the level
# most of its readings agree on.
DECK_TREND_PTS = 15  # 75 m at 5 m spacing
LIDAR_COVERAGE = 0.5  # a bridge counts as measured when at least this share of it has deck heights
MATCH_M = 10  # how far a route point may be from a bridge segment and still be on it
MAX_ANGLE_DEG = 30  # a bridge segment at a sharper angle than this is crossed over or under, not ridden
FILL_GAP_PTS = 4  # join bridge runs separated by this many unmatched points (20 m at 5 m spacing)
MIN_SPAN_PTS = 3  # drop bridge runs shorter than this many steps (15 m at 5 m spacing)
# A bridge spans a dip (a river, a rail cut). The 10 m bare-earth model smears that dip past the
# bridge's mapped ends, so a deck anchored there starts down in the dip and can climb or fall when the
# street is level (W 55th St over the West Side rail cut showed a false 7% climb). Each end is moved
# out to the dip's rim: while the ground keeps rising away from the bridge, up to this many points
# (50 m at 5 m spacing). An approach that climbs up to a bridge falls away from it, so it stays.
RIM_REACH_PTS = 10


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
    # A run this short is a route touching a bridge's end where it meets the street, not a crossing.
    spans = [s for s in spans if s["end"] - s["start"] >= MIN_SPAN_PTS]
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


class Decks:
    """LiDAR bridge deck heights on a 2 m grid, looked up by nearest cell."""

    def __init__(self, path: str | Path):
        d = np.load(path)
        x, y = to_xy(np.asarray(d["lat"]), np.asarray(d["lng"]))
        self.z = np.asarray(d["z"], dtype=float)
        self.tree = STRtree(shapely.points(x, y))

    def sample(self, points: list[tuple[float, float]]) -> list[float | None]:
        if not points:
            return []
        lat, lng = np.array(points).T
        x, y = to_xy(lat, lng)
        (pt_idx, deck_idx), _ = self.tree.query_nearest(shapely.points(x, y), max_distance=DECK_MATCH_M,
                                                        return_distance=True, all_matches=False)
        out: list[float | None] = [None] * len(points)
        for i, j in zip(pt_idx, deck_idx):
            out[i] = float(self.z[j])
        return out


_decks: Decks | None = None
_warned_no_decks = False


def load_decks() -> Decks | None:
    """The LiDAR deck heights, loaded on first use, or None if they haven't been prepared.

    Deck heights are optional: without them every bridge is a straight ramp between its ends, and
    plan_bike_route labels each one "estimated: straight ramp". A city with no classified LiDAR
    works the same way.
    """
    global _decks, _warned_no_decks
    if _decks is None:
        if not DECKS_PATH.exists():
            if not _warned_no_decks:
                log.warning("No bridge deck heights at %s; bridges will be straight ramps. "
                            "To add them: uv run scripts/prep_bridge_decks.py", DECKS_PATH)
                _warned_no_decks = True
            return None
        _decks = Decks(DECKS_PATH)
    return _decks


def deck_heights(points: list[tuple[float, float]], mask: list[bool], decks: Decks | None = None) -> list[float | None]:
    """LiDAR deck height at each masked (on-bridge) point; None elsewhere, where there is none,
    or for every point if no deck heights have been prepared."""
    idx = [i for i, m in enumerate(mask) if m]
    out: list[float | None] = [None] * len(points)
    decks = decks or load_decks()
    if idx and decks is not None:
        for i, z in zip(idx, decks.sample([points[i] for i in idx])):
            out[i] = z
    return out


def crossings(points: list[tuple[float, float]], bridges: Bridges | None = None, decks: Decks | None = None) -> list[dict]:
    """find_spans, plus the share of each span that has LiDAR deck heights ("deck_coverage")."""
    spans = find_spans(points, bridges)
    mask = [False] * len(points)
    for s in spans:
        mask[s["start"]:s["end"] + 1] = [True] * (s["end"] - s["start"] + 1)
    deck = deck_heights(points, mask, decks)
    for s in spans:
        run = deck[s["start"]:s["end"] + 1]
        s["deck_coverage"] = round(sum(z is not None for z in run) / len(run), 2)
    return spans


def _rolling_median(values: list[float], n: int) -> list[float]:
    half = n // 2
    return [float(np.median(values[max(0, k - half):k + half + 1])) for k in range(len(values))]


def _centered_mean(values: list[float], n: int) -> list[float]:
    """Moving average whose window shrinks evenly near the ends, so a straight ramp stays exact."""
    out = []
    for k in range(len(values)):
        half = min(n // 2, k, len(values) - 1 - k)
        out.append(float(np.mean(values[k - half:k + half + 1])))
    return out


def drop_stray_levels(ks: list[int], zs: list[float]) -> tuple[list[int], list[float]]:
    """Deck readings (point index, height) without short groups that jump to another level.

    Readings are grouped by gaps and by jumps; only a short group with a jump at either edge is
    dropped, so a deck that is merely missing a few readings keeps them all.
    """
    if not ks:
        return ks, zs
    groups, cur, jump_before = [], [0], False
    for a in range(1, len(ks)):
        near = ks[a] - ks[a - 1] <= DECK_NEIGHBOR_PTS
        jump = near and abs(zs[a] - zs[a - 1]) > DECK_STEP_M
        if jump or not near:
            groups.append((cur, jump_before, jump))
            cur, jump_before = [], jump
        cur.append(a)
    groups.append((cur, jump_before, False))
    if max(len(g) for g, _, _ in groups) < DECK_MIN_GROUP_PTS:
        return ks, zs  # nothing long enough to trust over the rest
    keep = [a for g, before, after in groups if len(g) >= DECK_MIN_GROUP_PTS or not (before or after) for a in g]
    return [ks[a] for a in keep], [zs[a] for a in keep]


def _centered_median(values: list[float], n: int) -> list[float]:
    """Rolling median whose window shrinks evenly near the ends, so a straight ramp stays exact."""
    out = []
    for k in range(len(values)):
        half = min(n // 2, k, len(values) - 1 - k)
        out.append(float(np.median(values[k - half:k + half + 1])))
    return out


def _stretches(ks: list[int]) -> list[tuple[int, int]]:
    """[start, end) positions of the runs of readings with no gap longer than DECK_GAP_PTS."""
    out, start = [], 0
    for a in range(1, len(ks) + 1):
        if a == len(ks) or ks[a] - ks[a - 1] > DECK_GAP_PTS:
            out.append((start, a))
            start = a
    return out


def drop_off_trend(ks: list[int], zs: list[float]) -> tuple[list[int], list[float]]:
    """Readings within DECK_STEP_M of the local trend of their stretch."""
    keep = []
    for a, b in _stretches(ks):
        trend = _centered_median(zs[a:b], DECK_TREND_PTS)
        keep += [a + i for i, t in enumerate(trend) if abs(zs[a + i] - t) <= DECK_STEP_M]
    return [ks[i] for i in keep], [zs[i] for i in keep]


def _mean_by_stretch(ks: list[int], zs: list[float]) -> list[float]:
    """_centered_mean within each stretch of readings, so no average reaches across a gap with no data
    (the middle of a long span, where the survey has no points)."""
    out = []
    for a, b in _stretches(ks):
        out += _centered_mean(zs[a:b], DECK_MEAN_PTS)
    return out


def _rim(out: list[float | None], mask: list[bool], k: int, step: int) -> int:
    """From k, just off a bridge, walk outward (step -1 or +1) while the ground keeps rising."""
    for _ in range(RIM_REACH_PTS):
        nxt = k + step
        if not 0 <= nxt < len(out) or mask[nxt] or out[k] is None or out[nxt] is None or out[nxt] <= out[k]:
            break
        k = nxt
    return k


def smooth_bridges(elevations: list[float | None], mask: list[bool],
                   deck: list[float | None] | None = None) -> list[float | None]:
    """Rebuild each run of bridge points from the ground at its ends and the deck heights between.

    The ends are taken at the rim of the dip the bridge spans (see RIM_REACH_PTS), and the smeared
    ground between rim and bridge is rebuilt with the deck.

    deck: LiDAR deck height per point (None where unknown); without it every bridge is a straight
    ramp between its ends. Points before the first known height or after the last (a run touching
    the start or end of the route, or an end with no data) are left as None, so they show up as gaps
    rather than invented grades.
    """
    out = list(elevations)
    deck = deck or [None] * len(out)
    n = len(out)
    i = 0
    while i < n:
        if not mask[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and mask[j + 1]:
            j += 1
        on_deck = [k for k in range(i, j + 1) if deck[k] is not None]
        known_k, known_z = drop_off_trend(on_deck, [deck[k] for k in on_deck])
        known_k, known_z = drop_stray_levels(known_k, _rolling_median(known_z, DECK_MEDIAN_PTS))
        known_z = _mean_by_stretch(known_k, known_z)
        lo, hi = i, j
        if i - 1 >= 0 and out[i - 1] is not None:
            r = _rim(out, mask, i - 1, -1)
            known_k.insert(0, r)
            known_z.insert(0, out[r])
            lo = r + 1
        if j + 1 < n and out[j + 1] is not None:
            r = _rim(out, mask, j + 1, +1)
            known_k.append(r)
            known_z.append(out[r])
            hi = r - 1
        for k in range(lo, hi + 1):
            if len(known_k) < 2 or k < known_k[0] or k > known_k[-1]:
                if i <= k <= j:  # bridge with nothing to rebuild it from; ground off the bridge stays
                    out[k] = None
            else:
                out[k] = float(np.interp(k, known_k, known_z))
        i = j + 1
    return out
