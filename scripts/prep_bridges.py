"""One-time prep: bridge segments for the five boroughs from NYC DCP's LION street map, for bridges.py.

Bare-earth elevation (USGS 3DEP) has no bridge decks, so routes need to know where bridges are to
smooth over them. LION marks each segment's roadway type in RW_TYPE, and 3 means Bridge (LION
metadata, "Roadway Type"). That covers road decks and the separate bike and pedestrian paths on the
big bridges (e.g. MANHATTAN BRIDGE BIKE PATH), plus street bridges over highways and rail cuts.

Source: NYC Department of City Planning, LION, served as an ArcGIS feature layer:
  https://services5.arcgis.com/GfwWNkhOj9bNBqoJ/ArcGIS/rest/services/LION/FeatureServer/0
Metadata: https://s-media.nyc.gov/agencies/dcp/assets/files/pdf/data-tools/bytes/lion_metadata.pdf

Run: uv run scripts/prep_bridges.py      (writes data/bridges_nyc.geojson)
"""

import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from settings import DATA_DIR  # noqa: E402

LAYER_URL = "https://services5.arcgis.com/GfwWNkhOj9bNBqoJ/ArcGIS/rest/services/LION/FeatureServer/0"
WHERE = "RW_TYPE = ' 3'"  # RW_TYPE is a 2-character string, space-padded: ' 3' is Bridge
FIELDS = "OBJECTID,Street,SegmentID,NonPed,BikeLane"
PAGE = 2000  # the layer's maxRecordCount
OUT = DATA_DIR / "bridges_nyc.geojson"


def fetch_page(offset: int) -> list[dict]:
    params = {
        "where": WHERE, "outFields": FIELDS, "outSR": 4326, "f": "geojson",
        "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": PAGE,
    }
    resp = requests.get(f"{LAYER_URL}/query", params=params, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"LION query failed: {data['error']}")
    return data["features"]


def to_feature(f: dict) -> dict | None:
    """A LION feature to the shape bridges.Bridges reads: a LineString with a readable name."""
    geom = f.get("geometry") or {}
    parts = geom.get("coordinates") or []
    if geom.get("type") == "MultiLineString":  # keep the longest part; LION segments are short
        parts = max(parts, key=len, default=[])
    if len(parts) < 2:
        return None
    props = f["properties"]
    street = (props.get("Street") or "").strip()
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": parts},
        "properties": {
            "name": street.title() or None,  # e.g. "Manhattan Bridge Bike Path"
            "segment_id": (props.get("SegmentID") or "").strip(),
            "non_ped": (props.get("NonPed") or "").strip(),  # V: vehicles only, D: bike/ped path
        },
    }


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    raw, offset = [], 0
    while True:
        page = fetch_page(offset)
        raw += page
        print(f"  {len(raw)} bridge segments so far")
        if len(page) < PAGE:
            break
        offset += PAGE
    features = [f for f in (to_feature(r) for r in raw) if f]
    data = {"type": "FeatureCollection", "features": features,
            "metadata": {"source": "NYC Department of City Planning, LION (RW_TYPE 3 = Bridge)", "url": LAYER_URL}}
    OUT.write_text(json.dumps(data))
    print(f"Done: {len(features)} LION bridge segments -> {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
