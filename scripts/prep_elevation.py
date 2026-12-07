"""One-time prep: USGS 3DEP 1/3 arc-second (~10 m) elevation for the five boroughs.

Source: USGS 3D Elevation Program, 1/3 arc-second DEM, as 1x1 degree cloud-optimized GeoTIFF tiles:
  https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w074/USGS_13_n41w074.tif
  https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w075/USGS_13_n41w075.tif
(n41w074 covers most of the city; n41w075 covers western Staten Island.)

The tiles are cloud-optimized, so only the NYC window of each is downloaded (tens of MB, not the
full ~400 MB tiles). They are merged and written to data/nyc_usgs_10m.tif, which elevation.Dem
samples with no changes. Values are meters (NAVD88), in the tiles' own CRS (NAD83 lat/lng).

Run: uv run scripts/prep_elevation.py      (writes data/nyc_usgs_10m.tif)
"""

import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from settings import DATA_DIR  # noqa: E402

TILES = [
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w074/USGS_13_n41w074.tif",
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w075/USGS_13_n41w075.tif",
]
# Five-borough bounding box (lng/lat), with a small margin.
BBOX = {"min_lng": -74.27, "min_lat": 40.49, "max_lng": -73.68, "max_lat": 40.92}
OUT = DATA_DIR / "nyc_usgs_10m.tif"

# Read the remote tiles with HTTP range requests and skip GDAL's directory listing of the bucket.
GDAL_ENV = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
            "GDAL_HTTP_MAX_RETRY": "3", "GDAL_HTTP_RETRY_DELAY": "2"}


def clip_and_merge(sources: list[str], bbox: dict, out: Path) -> dict:
    """Merge the bbox window of each source raster into one float32 GeoTIFF at out.

    The sources must share a CRS and resolution (the USGS tiles do). No-data becomes NaN, which is
    what elevation.Dem treats as missing. Returns a short summary for the log.
    """
    datasets = [rasterio.open(s) for s in sources]
    try:
        bounds = (bbox["min_lng"], bbox["min_lat"], bbox["max_lng"], bbox["max_lat"])
        mosaic, transform = merge(datasets, bounds=bounds, nodata=np.nan, dtype="float32")
        crs = datasets[0].crs
    finally:
        for d in datasets:
            d.close()

    band = mosaic[0]
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".partial.tif")  # so an interrupted run never leaves a half-written raster
    profile = {
        "driver": "GTiff", "width": band.shape[1], "height": band.shape[0], "count": 1, "dtype": "float32",
        "crs": crs, "transform": transform, "nodata": np.nan,
        "tiled": True, "blockxsize": 256, "blockysize": 256, "compress": "deflate", "predictor": 3,
    }
    with rasterio.open(tmp, "w", **profile) as dst:
        dst.write(band, 1)
    tmp.replace(out)

    valid = band[~np.isnan(band)]
    return {
        "size_px": band.shape[::-1],
        "missing_pct": round(100 * (1 - valid.size / band.size), 2),
        "min_m": round(float(valid.min()), 1) if valid.size else None,
        "max_m": round(float(valid.max()), 1) if valid.size else None,
    }


def main():
    start = time.time()
    print(f"Reading the NYC window from {len(TILES)} USGS 3DEP tiles (a few minutes on a slow connection)...")
    with rasterio.Env(**GDAL_ENV):
        summary = clip_and_merge(TILES, BBOX, OUT)
    w, h = summary["size_px"]
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e6:.0f} MB, {w} x {h} px) in {time.time() - start:.0f} s")
    print(f"Elevation {summary['min_m']} to {summary['max_m']} m; {summary['missing_pct']}% of the box has no data")


if __name__ == "__main__":
    main()
