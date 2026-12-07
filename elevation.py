"""The one place elevation data comes from. Swap the source here without touching the tools.

Source: USGS 3DEP 1/3 arc-second (about 10 m) DEM, which covers all five boroughs. It is prepared by
scripts/prep_elevation.py as one GeoTIFF clipped to the city. Bare-earth models drop bridges to the
water or valley below, so bridge segments are smoothed afterwards (see bridges.py).

The raster sampler (Dem) is Project 1's LiDAR sampler unchanged: it reads any single-band raster in any
CRS. Project 1's 1 m NYC LiDAR is not used for routing here; it is only a ground-truth reference
for the eval (evals/lidar_reference.py).
"""

import math
import threading
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer

from settings import DATA_DIR

DEM_PATH = str(DATA_DIR / "nyc_usgs_10m.tif")
CHUNK = 200  # points per raster window read (~1 km of route at 5 m spacing)


class Dem:
    """An elevation raster opened once and sampled with bilinear interpolation."""

    def __init__(self, path: str):
        self.ds = rasterio.open(path)
        self.to_dem = Transformer.from_crs("EPSG:4326", self.ds.crs, always_xy=True)
        self.lock = threading.Lock()  # rasterio datasets aren't thread-safe

    def sample(self, points: list[tuple[float, float]]) -> list[float | None]:
        """Elevation in meters at each (lat, lng), or None outside the raster or over no data."""
        out = []
        for start in range(0, len(points), CHUNK):
            out += self._sample_chunk(points[start:start + CHUNK])
        return out

    def _sample_chunk(self, points):
        lats, lngs = zip(*points)
        xs, ys = self.to_dem.transform(lngs, lats)
        # Fractional pixel coordinates, measured from pixel centers.
        inv = ~self.ds.transform
        cols, rows = zip(*(inv @ (x, y) for x, y in zip(xs, ys)))
        cols, rows = np.array(cols) - 0.5, np.array(rows) - 0.5

        c0, r0 = max(0, math.floor(cols.min())), max(0, math.floor(rows.min()))
        c1, r1 = min(self.ds.width - 1, math.floor(cols.max()) + 1), min(self.ds.height - 1, math.floor(rows.max()) + 1)
        if c1 < c0 or r1 < r0:
            return [None] * len(points)  # chunk entirely outside the raster
        with self.lock:
            grid = self.ds.read(1, window=((r0, r1 + 1), (c0, c1 + 1)))

        out = []
        for c, r in zip(cols, rows):
            ci, ri = math.floor(c) - c0, math.floor(r) - r0
            if ci < 0 or ri < 0 or ci + 1 >= grid.shape[1] or ri + 1 >= grid.shape[0]:
                out.append(None)
                continue
            fc, fr = c - math.floor(c), r - math.floor(r)
            q = grid[ri:ri + 2, ci:ci + 2]
            v = (q[0, 0] * (1 - fc) * (1 - fr) + q[0, 1] * fc * (1 - fr)
                 + q[1, 0] * (1 - fc) * fr + q[1, 1] * fc * fr)
            out.append(None if np.isnan(v) else float(v))
        return out


_dem: Dem | None = None


def load_dem() -> Dem:
    """The elevation raster, opened on first use. Fails loudly if scripts/prep_elevation.py hasn't been run."""
    global _dem
    if _dem is None:
        if not Path(DEM_PATH).exists():
            raise RuntimeError(f"Elevation raster not found at {DEM_PATH}. Run: uv run scripts/prep_elevation.py")
        _dem = Dem(DEM_PATH)
    return _dem


def get_elevations(points: list[tuple[float, float]]) -> list[float | None]:
    """Elevation in meters for each (lat, lng) along a route, in order; None where there's no data.

    The bare-earth raster has no bridge decks, so bridge spans are rebuilt from LiDAR deck heights
    (bridges.py), or a straight ramp between their ends where there are none.
    """
    import bridges

    raw = load_dem().sample(points)
    mask = bridges.bridge_mask(points)
    return bridges.smooth_bridges(raw, mask, bridges.deck_heights(points, mask))
