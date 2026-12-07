"""Build everything in data/ in order. Run once: uv run scripts/prep_data.py

  1. prep_elevation.py   USGS 3DEP 10 m elevation for the five boroughs (~60 MB, about a minute)
  2. prep_bridges.py     LION bridge segments, so elevation can be rebuilt across bridge decks
  2b. prep_bridge_decks.py  LiDAR deck heights along those segments (needs step 2)
  3. prep_bike_lanes.py  NYC DOT bike facilities, all boroughs

TODO, as the features land: prep_osm_lanes.py (OSM fallback).
Steps whose output already exists are skipped; delete a file in data/ to rebuild it.
"""

import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
STEPS = [
    ("prep_elevation.py", "nyc_usgs_10m.tif"),
    ("prep_bridges.py", "bridges_nyc.geojson"),
    ("prep_bridge_decks.py", "bridge_decks_nyc.npz"),
    ("prep_bike_lanes.py", "bike_routes_nyc.geojson"),
]

for script, output in STEPS:
    if (DATA / output).exists():
        print(f"skip {script}: data/{output} exists")
        continue
    print(f"run  {script}")
    runpy.run_path(str(HERE / script), run_name="__main__")
