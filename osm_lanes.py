"""OpenStreetMap cycleway tags as a fallback where NYC DOT's bike map has no segment. STUB.

DOT's map is the city-grade source; OSM fills the gaps (new lanes, park paths, greenway connectors).
OSM's weak spot is "protected": it can be a separate highway=cycleway, a lane with separation tags
(cycleway:*:separation), or untagged, and one-way direction is often missing. So OSM matches are
reported with source "osm" and the eval measures how often they agree with DOT.

Plan:
  1. scripts/prep_osm_lanes.py pulls bike-relevant ways for the five boroughs from Overpass into
     data/osm_lanes_nyc.geojson, keeping highway, cycleway*, oneway*, bicycle, and separation tags.
  2. tier_of(tags) maps those tags onto bike_lanes.TIERS.
  3. fill(points, tiers) replaces "none" tiers with the OSM tier where a way matches, and returns
     the source per point ("dot", "osm", or None).
"""

from settings import DATA_DIR

DATA_PATH = DATA_DIR / "osm_lanes_nyc.geojson"


def tier_of(tags: dict) -> str:
    """bike_lanes tier ("protected", "painted", "shared", "none", "unpaved") for one OSM way's tags. TODO."""
    raise NotImplementedError


def fill(points: list[tuple[float, float]], tiers: list[str]) -> tuple[list[str], list[str | None]]:
    """Fill DOT gaps from OSM. Returns (tiers, source per point). Until implemented, changes nothing."""
    return tiers, ["dot" if t != "none" else None for t in tiers]
