"""Bridge smoothing for elevation profiles. STUB.

Bare-earth elevation models (USGS 3DEP included) remove bridges, so a route over the Brooklyn Bridge
"drops" to the East River and climbs back out. That shows up as a false steep descent and climb.

Plan:
  1. scripts/prep_bridges.py pulls OSM ways tagged bridge=yes that bikes can use (Overpass), for the
     five boroughs, into data/bridges_nyc.geojson.
  2. bridge_mask() marks which resampled route points fall on a bridge span.
  3. smooth_bridges() replaces elevations on each masked run with a straight line between the
     elevations at the two ends (the abutments), so the deck's grade is the ramp's grade.

Until this lands, grade.py's ARTIFACT_PCT check flags implausible grades as possible artifacts.
"""

from settings import DATA_DIR

BRIDGES_PATH = DATA_DIR / "bridges_nyc.geojson"


def bridge_mask(points: list[tuple[float, float]]) -> list[bool]:
    """True for each (lat, lng) that sits on a bridge span. TODO: match against OSM bridge ways."""
    return [False] * len(points)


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
