"""One-time prep: street and park trees, and parks, for the scenery metric (scenery.py).

Sources (NYC Open Data, both maintained by NYC Parks):
  Forestry Tree Points (hn5i-inap): every tree NYC Parks manages, on streets and in parks. Only
    living trees are kept (tpstructure = 'Full'; stumps, retired, and planting sites are dropped).
    https://data.cityofnewyork.us/Environment/Forestry-Tree-Points/hn5i-inap
  Parks Properties (enfh-gkve): park boundaries. Sites that aren't green space to ride past
    (buildings and institutions, operations yards, lots) are dropped.
    https://data.cityofnewyork.us/Recreation/Parks-Properties/enfh-gkve

Writes data/trees_nyc.npz (lat, lng) and data/parks_nyc.geojson (name, category, waterfront).
Run: uv run scripts/prep_scenery.py
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from settings import DATA_DIR  # noqa: E402

TREES_URL = "https://data.cityofnewyork.us/resource/hn5i-inap.json"
PARKS_URL = "https://data.cityofnewyork.us/resource/enfh-gkve.geojson"
TREES_OUT = DATA_DIR / "trees_nyc.npz"
PARKS_OUT = DATA_DIR / "parks_nyc.geojson"
PAGE = 50_000
NOT_GREEN = ("Buildings/Institutions", "Operations", "Lot")


def get(url: str, params: dict):
    """GET with retries: NYC Open Data answers 'Service unavailable' now and then."""
    for attempt in range(5):
        try:
            resp = requests.get(url, params=params, timeout=180)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError):
            if attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))


def trees(out: Path = TREES_OUT):
    lat, lng, offset = [], [], 0
    while True:
        rows = get(TREES_URL, {"$select": "location", "$where": "tpstructure='Full' AND location IS NOT NULL",
                               "$order": "objectid", "$limit": PAGE, "$offset": offset})
        for r in rows:
            x, y = r["location"]["coordinates"]
            lng.append(x)
            lat.append(y)
        offset += PAGE
        print(f"  trees: {len(lat):,}", flush=True)
        if len(rows) < PAGE:
            break
    np.savez_compressed(out, lat=np.array(lat, np.float32), lng=np.array(lng, np.float32),
                        source=np.array("NYC Parks, Forestry Tree Points (hn5i-inap), living trees"))
    print(f"Trees: {len(lat):,} -> {out} ({out.stat().st_size / 1e6:.1f} MB)", flush=True)


def parks(out: Path = PARKS_OUT):
    data = get(PARKS_URL, {"$select": "multipolygon,signname,typecategory,waterfront", "$limit": 10_000})
    keep = []
    for f in data["features"]:
        p = f["properties"]
        if not f.get("geometry") or p.get("typecategory") in NOT_GREEN:
            continue
        keep.append({"type": "Feature", "geometry": f["geometry"],
                     "properties": {"name": p.get("signname"), "category": p.get("typecategory"),
                                    "waterfront": p.get("waterfront") == "Yes"}})
    out.write_text(json.dumps({"type": "FeatureCollection", "features": keep,
                               "metadata": {"source": "NYC Parks, Parks Properties (enfh-gkve)", "url": PARKS_URL}}))
    print(f"Parks: {len(keep):,} of {len(data['features']):,} properties -> {out} "
          f"({out.stat().st_size / 1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    parks()
    trees()
