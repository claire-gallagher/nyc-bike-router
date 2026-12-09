"""Grade analysis for a route: resample it, look up elevations, and find climbs too steep for the rider.

Carried over from Project 1 (rollerblade-router). The math is unchanged; the limits are placeholders
until the survey profile sets them (see rider_profile.RiderProfile).

Grades are percent, signed by travel direction: positive is uphill, negative is downhill. Only climbs
are ever flagged: on a bike, descents are not a constraint.

Climbs are found from the 10 m and 30 m grades, so the rider sees every steep pitch, but a climb only
fails a route when it stays over the limit across RIDE_WINDOW_M (100 m): a rider can push through a
short steep block (or walk it); a sustained climb is what wears a new rider out. (Project 1's skating
rule failed any pitch over the limit longer than 75 m or 3 m high: on skates the short pitch is the
danger.)
"""

import math
from collections import Counter
from dataclasses import dataclass

from elevation import get_elevations


SPACING_M = 5  # resample the route every this many meters
SHORT_WINDOW_M = 10  # catches brief steep stretches
LONG_WINDOW_M = 30  # measures sustained hills
RIDE_WINDOW_M = 100  # a bike climb is judged over this: shorter, steeper pitches can be pushed through
ARTIFACT_PCT = 12  # steeper than this is probably a bridge/overpass, not a real hill
MERGE_GAP_M = 10  # join climbs closer than this
MIN_CHANGE_M = 1.0  # ignore climbs that gain less than this


# Grade limits (percent) for bikes by the survey's elevation score: 1 = flat, 5 = bring it on. A climb
# fails a route when its grade over RIDE_WINDOW_M is above the limit; steeper short pitches don't.
# Anchored on bike-facility design guidance: 5% is the desirable maximum for any length, steeper is
# acceptable only for short distances. Sized for a Citi Bike classic (heavy, 3 gears).
# Only climbs are limited: a bike can brake, so descents are never flagged. 5 tops out at ARTIFACT_PCT: anything steeper is already set aside as a likely data
# artifact, so 5 in effect has no grade limit.
ELEVATION_LIMITS = {
    1: {"max_uphill_pct": 3},  # barely noticeable on a Citi Bike
    2: {"max_uphill_pct": 5},  # the guidance's any-length maximum
    3: {"max_uphill_pct": 7},  # neutral default: short steep blocks are OK
    4: {"max_uphill_pct": 9},
    5: {"max_uphill_pct": ARTIFACT_PCT},
}


@dataclass
class Stretch:
    """A climb over the rider's limit."""

    start_m: float  # distance along the route
    end_m: float
    max_grade_pct: float  # steepest short-window grade, as a positive number
    sustained_grade_pct: float  # steepest long-window grade, as a positive number
    elevation_change_m: float  # meters climbed across the stretch
    street: str
    prev_street: str | None  # the streets before and after, as rough cross streets
    next_street: str | None
    possible_artifact: bool
    ride_grade_pct: float = 0.0  # steepest grade over RIDE_WINDOW_M within the climb
    fails: bool = False  # sustained over the limit for RIDE_WINDOW_M with real gain: fails the route

    @property
    def length_m(self) -> float:
        return self.end_m - self.start_m


@dataclass
class RouteAnalysis:
    points: list[tuple[float, float]]  # resampled (lat, lng)
    dist_m: list[float]  # distance along the route at each point
    streets: list[str]  # street at each point
    elevations: list[float | None]  # meters at each point; None where there's no data
    short_pct: list[float | None]  # short-window grade at each point
    long_pct: list[float | None]
    ride_pct: list[float | None] | None = None  # RIDE_WINDOW_M grade; None: built by hand, use long_pct


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def step_streets(steps: list[dict]) -> list[str]:
    """Each step's street. Unnamed steps ('Turn right') take the previous step's street."""
    names = [s.get("street") for s in steps]
    first = next((n for n in names if n), "unnamed path")
    out, last = [], first
    for n in names:
        last = n or last
        out.append(last)
    return out


def resample(steps: list[dict], spacing_m: float) -> tuple[list[tuple[float, float]], list[float], list[str]]:
    """Points every spacing_m along the route's steps, with distance along the route and street at each."""
    streets = step_streets(steps)
    points, dists, names = [], [], []
    traveled, next_at, prev = 0.0, 0.0, None
    for step, street in zip(steps, streets):
        for p in step["points"]:
            if prev is None:
                points.append(p); dists.append(0.0); names.append(street)
                next_at, prev = spacing_m, p
                continue
            seg = haversine_m(prev, p)
            # Emit every sample that falls inside this segment, interpolating linearly.
            while seg > 0 and next_at <= traveled + seg:
                t = (next_at - traveled) / seg
                points.append((prev[0] + t * (p[0] - prev[0]), prev[1] + t * (p[1] - prev[1])))
                dists.append(next_at); names.append(street)
                next_at += spacing_m
            traveled += seg
            prev = p
    # Always end exactly at the destination.
    if prev is not None and traveled - dists[-1] > 0.5:
        points.append(prev); dists.append(traveled); names.append(streets[-1])
    return points, dists, names


def window_grades(dist_m: list[float], elev: list[float | None], window_m: float, spacing_m: float) -> list[float | None]:
    """Grade at each point over a window centered on it (clipped at the route's ends)."""
    half = max(1, round(window_m / 2 / spacing_m))
    n = len(dist_m)
    out = []
    for i in range(n):
        a, b = max(0, i - half), min(n - 1, i + half)
        if elev[a] is None or elev[b] is None or dist_m[b] <= dist_m[a]:
            out.append(None)
        else:
            out.append(100 * (elev[b] - elev[a]) / (dist_m[b] - dist_m[a]))
    return out


def analyze_route(steps: list[dict], elevation_fn=get_elevations) -> RouteAnalysis:
    """Resample a route (steps from stadia.compute_bike_routes), fetch elevations, and compute grades."""
    points, dists, streets = resample(steps, SPACING_M)
    elevations = elevation_fn(points)
    return RouteAnalysis(
        points=points,
        dist_m=dists,
        streets=streets,
        elevations=elevations,
        short_pct=window_grades(dists, elevations, SHORT_WINDOW_M, SPACING_M),
        long_pct=window_grades(dists, elevations, LONG_WINDOW_M, SPACING_M),
        ride_pct=window_grades(dists, elevations, RIDE_WINDOW_M, SPACING_M),
    )


# A climb continues while the grade stays steeper than this, so a stretch covers the whole climb, not
# just its steepest part. Tunable (was tuned for skates).
HILL_PCT = 1.5


def _climb_extent(a: RouteAnalysis, lo: int, hi: int) -> tuple[int, int]:
    """Widen [lo, hi] while the route keeps climbing."""
    g = a.short_pct
    while lo > 0 and g[lo - 1] is not None and g[lo - 1] > HILL_PCT:
        lo -= 1
    while hi < len(g) - 1 and g[hi + 1] is not None and g[hi + 1] > HILL_PCT:
        hi += 1
    return lo, hi


def find_stretches(a: RouteAnalysis, max_up: float) -> list[Stretch]:
    """Climbs where the short or long grade exceeds max_up, in route order. Descents are never flagged.

    Climbs that gain less than MIN_CHANGE_M are left out.
    """
    over = [any(g is not None and g > max_up for g in (s, l)) for s, l in zip(a.short_pct, a.long_pct)]

    # Runs of over-limit points, as [first_index, last_index]; short gaps are bridged.
    runs = []
    for i, flagged in enumerate(over):
        if not flagged:
            continue
        if runs and a.dist_m[i] - a.dist_m[runs[-1][1]] <= MERGE_GAP_M + SPACING_M:
            runs[-1][1] = i
        else:
            runs.append([i, i])

    half = max(1, round(SHORT_WINDOW_M / 2 / SPACING_M))
    elev = a.elevations
    # Steep runs on the same climb become one stretch, not several fragments that each claim the
    # whole climb's gain.
    climbs = []
    for i, j in runs:
        # Each point's grade spans half a window either side, so the stretch does too.
        lo, hi = max(0, i - half), min(len(a.dist_m) - 1, j + half)
        h0, h1 = _climb_extent(a, lo, hi)
        if climbs and lo <= climbs[-1]["h1"]:
            climbs[-1].update(j=j, hi=hi, h1=max(climbs[-1]["h1"], h1))
        else:
            climbs.append({"i": i, "j": j, "lo": lo, "hi": hi, "h0": h0, "h1": h1})

    stretches = []
    for c in climbs:
        i, j, lo, hi, h0, h1 = (c[k] for k in ("i", "j", "lo", "hi", "h0", "h1"))
        short = [g for g in a.short_pct[i:j + 1] if g is not None]
        long = [g for g in a.long_pct[i:j + 1] if g is not None]
        gain = elev[h1] - elev[h0] if elev[h1] is not None and elev[h0] is not None else 0.0
        if gain < MIN_CHANGE_M:
            continue
        street = Counter(a.streets[lo:hi + 1]).most_common(1)[0][0]
        before = [s for s in a.streets[:lo] if s != street]
        after = [s for s in a.streets[hi + 1:] if s != street]
        max_grade = max(short, default=0.0)
        ride_src = a.ride_pct if a.ride_pct is not None else a.long_pct
        ride = max((g for g in ride_src[lo:hi + 1] if g is not None), default=0.0)
        stretches.append(Stretch(
            start_m=a.dist_m[lo],
            end_m=a.dist_m[hi],
            max_grade_pct=round(max_grade, 1),
            sustained_grade_pct=round(max(long, default=0.0), 1),
            elevation_change_m=round(gain, 1),
            street=street,
            prev_street=before[-1] if before else None,
            next_street=after[0] if after else None,
            possible_artifact=max_grade > ARTIFACT_PCT,
            ride_grade_pct=round(ride, 1),
            fails=ride > max_up and gain > WALKABLE_CLIMB_M,
        ))
    return stretches


def steepest_climb(a: RouteAnalysis, limit: float | None = None) -> tuple[float, str | None]:
    """Steepest real climb: its short-window grade and street.

    Uses the same rules as find_stretches, so bumps under MIN_CHANGE_M and likely artifacts are skipped.
    Pass the route's climb limit too: at the 1% threshold a real pitch can merge with a nearby artifact
    and be dropped with it, while at the limit it stands alone and is reported to the rider.
    """
    found = find_stretches(a, max_up=1.0) + (find_stretches(a, max_up=limit) if limit else [])
    candidates = [s for s in found if not s.possible_artifact]
    if not candidates:
        return 0.0, None
    best = max(candidates, key=lambda s: s.max_grade_pct)
    return best.max_grade_pct, best.street


def data_gaps(a: RouteAnalysis) -> list[dict]:
    """Parts of the route with no elevation data: start/end distance and the streets involved."""
    gaps, start = [], None
    elev = a.elevations + [0.0]  # sentinel closes a gap that runs to the end
    for i, e in enumerate(elev):
        if e is None and start is None:
            start = i
        elif e is not None and start is not None:
            streets = list(dict.fromkeys(a.streets[start:i]))
            gaps.append({"start_m": round(a.dist_m[start]), "end_m": round(a.dist_m[i - 1]), "streets": streets})
            start = None
    return gaps


# A climb that gains no more than this never fails a route, whatever its grade (it guards low limits).
WALKABLE_CLIMB_M = 3.0


def is_walkable_climb(s: Stretch) -> bool:
    """A short pitch: over the limit somewhere, but not sustained over it for RIDE_WINDOW_M. It is
    reported to the rider (push through it or walk it) but doesn't fail the route."""
    return not s.fails


def suitability(a: RouteAnalysis) -> dict[int, dict]:
    """For each elevation score (1-5): {"verdict": "yes" | "no" | "unknown", "short_climbs_to_walk": n}.

    "no": a climb over the score's limit that is too long or high to walk. Descents never fail.
    "unknown": nothing over the limits, but parts of the route have no elevation data.
    Likely artifacts (bridges, overpasses) don't count against a score.
    """
    gaps = bool(data_gaps(a))
    out = {}
    for level, limits in ELEVATION_LIMITS.items():
        over = [s for s in find_stretches(a, limits["max_uphill_pct"]) if not s.possible_artifact]
        walkable = [s for s in over if is_walkable_climb(s)]
        verdict = "no" if len(walkable) < len(over) else "unknown" if gaps else "yes"
        out[level] = {"verdict": verdict, "short_climbs_to_walk": len(walkable)}
    return out
