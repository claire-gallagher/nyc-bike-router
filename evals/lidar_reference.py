"""Ground-truth elevation from Project 1's 2017 NYC LiDAR, for the eval only. STUB.

Routing uses USGS 10 m everywhere (elevation.py). This module samples the 1 m LiDAR raster that
rollerblade-router's scripts/prep_lidar.py builds (Manhattan only today; the 2017 survey covers all
five boroughs, so other areas need a re-cut) and compares grades on the same routes.

Expects the raster at data/lidar_reference_1m.tif. It is not built by this repo's prep scripts.
"""

from settings import DATA_DIR

LIDAR_PATH = DATA_DIR / "lidar_reference_1m.tif"


def compare(points: list[tuple[float, float]]) -> dict:
    """USGS vs. LiDAR on one resampled route: steepest-climb difference and flagged-hill overlap. TODO."""
    raise NotImplementedError
