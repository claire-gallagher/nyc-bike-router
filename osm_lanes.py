"""OpenStreetMap's bike infrastructure, in NYC DOT's lane format, to measure against DOT's map.

DOT's map is the city-grade source. OSM is what any other city would have, so evals part E
measures how far it agrees with DOT on the same routes. OSM's weak spots: "protected" can be a
separate highway=cycleway, a lane with separation tags, or untagged, and lanes on one-way streets
need the oneway tags to get their direction.

scripts/prep_osm_lanes.py pulls the ways from Overpass into data/osm_lanes_nyc.geojson, with
facilities() turning each way's tags into DOT's ft_facilit / tf_facilit values, so
bike_lanes.BikeLanes reads and matches it exactly like DOT's map.

fill() is where OSM would fill DOT's gaps in the app. It isn't switched on: routes use DOT only.
"""

import functools

from settings import DATA_DIR

DATA_PATH = DATA_DIR / "osm_lanes_nyc.geojson"

UNPAVED = {"unpaved", "dirt", "gravel", "fine_gravel", "compacted", "ground", "grass", "sand", "mud", "earth",
           "woodchips", "pebblestone"}
# OSM cycleway values -> DOT facility names (bike_lanes.TIER_OF maps those onto tiers).
VALUE = {
    "track": "Protected", "separate": "Protected", "opposite_track": "Protected",
    "lane": "Conventional", "opposite_lane": "Conventional", "buffered_lane": "Conventional Buffered",
    "shared_lane": "Shared", "share_busway": "Shared", "opposite_share_busway": "Shared", "shared": "Shared",
}
CAR_FREE = {"path", "footway", "pedestrian", "track", "bridleway"}


def _yes(v) -> bool:
    return str(v).lower() in ("yes", "true", "1")


def facilities(tags: dict) -> tuple[str | None, str | None]:
    """(along, against) the way's drawn direction, as DOT facility names, or None where a cyclist has
    no facility in that direction."""
    hw = tags.get("highway", "")
    unpaved = tags.get("surface", "") in UNPAVED
    oneway = _yes(tags.get("oneway")) or tags.get("junction") == "roundabout"
    bike_oneway = oneway and tags.get("oneway:bicycle", "") != "no"
    if hw == "cycleway" or (hw in CAR_FREE and tags.get("bicycle") in ("designated", "yes")):
        kind = "Unpaved" if unpaved else "Protected"  # its own path, away from cars
        return kind, None if bike_oneway else kind

    def side(key):
        v = tags.get(f"cycleway:{key}") or tags.get("cycleway:both") or tags.get("cycleway")
        if v not in VALUE:
            return None, False
        kind = VALUE[v]
        sep = tags.get(f"cycleway:{key}:separation") or tags.get("cycleway:both:separation") or ""
        if kind.startswith("Conventional") and sep and sep not in ("no", "none"):
            kind = "Protected"  # a lane with a physical barrier
        contra = v.startswith("opposite") or tags.get(f"cycleway:{key}:oneway") == "-1"
        two_way = tags.get(f"cycleway:{key}:oneway") == "no"
        return kind, (contra, two_way)

    right, rdir = side("right")
    left, ldir = side("left")
    along = against = None
    for kind, d, natural_along in ((right, rdir, True), (left, ldir, False)):
        if not kind:
            continue
        contra, two_way = d
        if oneway:  # on a one-way street, either side's lane runs with traffic unless marked otherwise
            serves_along, serves_against = not contra or two_way, contra or two_way
        else:  # two-way street: the right side runs along the drawn direction, the left against it
            serves_along = natural_along != contra or two_way
            serves_against = (not natural_along) != contra or two_way
        if serves_along:
            along = _better(along, kind)
        if serves_against:
            against = _better(against, kind)
    return along, against


def _better(a: str | None, b: str) -> str:
    import bike_lanes
    rank = lambda f: bike_lanes.RANK.get(bike_lanes.TIER_OF.get(f), 99)  # noqa: E731
    return b if a is None or rank(b) < rank(a) else a


def tier_of(tags: dict) -> str:
    """The best bike_lanes tier this way offers in either direction ("none" if it has no facility)."""
    import bike_lanes
    found = [bike_lanes.TIER_OF[f] for f in facilities(tags) if f]
    return min(found, key=lambda t: bike_lanes.RANK[t]) if found else "none"


@functools.lru_cache(maxsize=1)
def load():
    """OSM's lanes as a bike_lanes.BikeLanes, or None if scripts/prep_osm_lanes.py hasn't been run."""
    import bike_lanes
    return bike_lanes.BikeLanes(str(DATA_PATH)) if DATA_PATH.exists() else None


def fill(points: list[tuple[float, float]], tiers: list[str]) -> tuple[list[str], list[str | None]]:
    """Fill DOT gaps from OSM. Returns (tiers, source per point). Not switched on: changes nothing."""
    return tiers, ["dot" if t != "none" else None for t in tiers]
