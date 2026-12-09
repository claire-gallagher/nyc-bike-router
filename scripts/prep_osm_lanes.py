"""Pull OpenStreetMap's bike infrastructure for the five boroughs into data/osm_lanes_nyc.geojson.

Each way is written in NYC DOT's lane format (ft_facilit / tf_facilit, the facility along and
against the way's drawn direction), so bike_lanes.BikeLanes can read it and match routes the same
way it matches DOT's map. That makes the OSM vs DOT comparison in the evals (part E) like for like.
The tag-to-facility rules are osm_lanes.facilities().

Run:  uv run scripts/prep_osm_lanes.py
"""

import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import osm_lanes  # noqa: E402

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
BBOX = (40.49, -74.27, 40.92, -73.68)  # south, west, north, east: the five boroughs (places.SERVICE_AREA)
QUERY = """
[out:json][timeout:300];
(
  way["highway"="cycleway"]({bbox});
  way["highway"~"^(path|footway|pedestrian|track|bridleway)$"]["bicycle"~"^(designated|yes)$"]({bbox});
  way["highway"]["cycleway"]({bbox});
  way["highway"]["cycleway:both"]({bbox});
  way["highway"]["cycleway:left"]({bbox});
  way["highway"]["cycleway:right"]({bbox});
);
out tags geom;
"""


def main():
    query = QUERY.replace("{bbox}", ",".join(map(str, BBOX)))
    start = time.monotonic()
    resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=600,
                         headers={"User-Agent": "nyc-bike-router-prep/1.0"})
    resp.raise_for_status()
    elements = resp.json().get("elements", [])
    features = []
    for el in elements:
        geom = el.get("geometry") or []
        if el.get("type") != "way" or len(geom) < 2:
            continue
        ft, tf = osm_lanes.facilities(el.get("tags", {}))
        if not ft and not tf:
            continue
        features.append({"type": "Feature",
                         "geometry": {"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in geom]},
                         "properties": {"street": el["tags"].get("name", ""), "ft_facilit": ft, "tf_facilit": tf,
                                        "osm_id": el["id"]}})
    osm_lanes.DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    osm_lanes.DATA_PATH.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    print(f"{len(features)} ways with bike facilities ({len(elements)} fetched) in {time.monotonic() - start:.0f} s "
          f"-> {osm_lanes.DATA_PATH}")


if __name__ == "__main__":
    main()
