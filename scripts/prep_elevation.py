"""One-time prep: USGS 3DEP 1/3 arc-second (~10 m) elevation for the five boroughs. STUB.

Source: USGS 3D Elevation Program, 1/3 arc-second DEM, as 1x1 degree cloud-optimized GeoTIFF tiles:
  https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w074/USGS_13_n41w074.tif
  https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w075/USGS_13_n41w075.tif
(n41w074 covers most of the city; n41w075 covers western Staten Island.)

Plan: stream only the NYC window from each tile with rasterio (same approach as Project 1's
prep_lidar.py), merge, and write data/nyc_usgs_10m.tif. elevation.Dem samples it with no changes.

Run: uv run scripts/prep_elevation.py      (writes data/nyc_usgs_10m.tif)
"""

from pathlib import Path

TILES = [
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w074/USGS_13_n41w074.tif",
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n41w075/USGS_13_n41w075.tif",
]
# Five-borough bounding box (lng/lat), with a small margin.
BBOX = {"min_lng": -74.27, "min_lat": 40.49, "max_lng": -73.68, "max_lat": 40.92}
OUT = Path(__file__).resolve().parent.parent / "data" / "nyc_usgs_10m.tif"


def main():
    raise NotImplementedError("TODO: window-read each tile over BBOX, merge, and write OUT.")


if __name__ == "__main__":
    main()
