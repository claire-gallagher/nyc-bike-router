"""One-time prep: bridge deck heights from the 2017 NYC LiDAR point cloud, for bridges.py.

Bare-earth elevation (USGS 3DEP, and the LiDAR bare-earth DEM) has no bridge decks. The LiDAR point
cloud does: the 2017 NYC Topobathy survey classifies deck returns as class 17 ("Bridge Deck", the
ASPRS LAS standard class that USGS/NOAA lidar specs use), so the same step works for any city whose
lidar is classified that way.

Source: NOAA's Entwine (EPT) copy of the 2017 NYC Topobathy LiDAR point cloud (NOAA dataset 9306,
the same survey as Project 1's bare-earth DEM, 9307). NAD83(2011) / UTM 18N, NAVD88 meters.
  https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/entwine/geoid18/9306/ept.json

Only the octree nodes around bike-usable LION bridge segments (data/bridges_nyc.geojson, NonPed not
"V") are read, down to DEPTH (about 0.7 m point spacing). Class 17 points within BUFFER_M of those
segments are thinned to one median height per CELL_M grid cell and written to
data/bridge_decks_nyc.npz (lat, lng, z).

Each node's deck points are saved under data/bridge_deck_nodes/ as they arrive, so an interrupted
run resumes where it stopped. Delete that folder to start over.

Only bridges at least MIN_LENGTH_M long in total (all segments sharing a LION name) are read: the river
crossings, where the deck rises and falls along the span. Short overpasses barely hump, so they keep the
straight-ramp estimate. All 613 bike-usable bridges means 6,437 nodes (about 70 min); the 73 bridges of
300 m or more, 2,545 nodes (about 30 min). --min-length 0 reads them all.

Some pieces of a long bridge are filed under another name (e.g. "Brooklyn Brdg Ped And Bike Path", an
approach of the Brooklyn Bridge path), so a second pass also reads every shorter segment within
TOUCHING_M of a long one, into its own cache folder (the first pass's cached nodes hold only points
inside its own area). Both passes are thinned together into one file.

Run after prep_bridges.py:  uv run scripts/prep_bridge_decks.py [--workers 6] [--min-length 300]
"""

import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import laspy
import numpy as np
import requests
import shapely
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from settings import DATA_DIR  # noqa: E402

EPT_URL = "https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/entwine/geoid18/9306/"
DEPTH = 9  # deepest octree level read: ~93 m nodes, ~0.7 m point spacing at this level
BUFFER_M = 12  # keep deck points this close to a bridge segment (decks are wider than centerlines)
CELL_M = 2.0  # output grid: one median deck height per cell
DECK_CLASS = 17
WORKERS = 6  # unpacking LAZ is CPU-heavy: more workers starve the rest of the machine
MIN_LENGTH_M = 300  # bridges shorter than this in total keep the straight-ramp estimate
TOUCHING_M = 30  # ...unless a segment is this close to a long bridge: then it is part of that crossing
BRIDGES = DATA_DIR / "bridges_nyc.geojson"
OUT = DATA_DIR / "bridge_decks_nyc.npz"
NODE_CACHE = DATA_DIR / "bridge_deck_nodes"
PROGRESS_EVERY = 50

TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:6347", always_xy=True)
TO_LL = Transformer.from_crs("EPSG:6347", "EPSG:4326", always_xy=True)


def bridge_area(path: Path, bbox: tuple | None = None, min_length_m: float = 0, touching_m: float | None = None):
    """Union of BUFFER_M buffers around bike-usable bridge segments, in UTM meters.

    bbox (min_lng, min_lat, max_lng, max_lat) limits it to one area, for trying the script out.
    min_length_m skips bridges whose segments (grouped by name) add up to less than that. With
    touching_m, returns instead the skipped segments that lie within touching_m of a kept one.
    """
    usable = [f for f in json.loads(path.read_text())["features"]
              if f["properties"].get("non_ped") != "V"]  # "V": vehicles only, highway decks bikes never ride
    total = {}
    for f in usable:
        x, y = TO_UTM.transform(*np.array(f["geometry"]["coordinates"]).T)
        name = f["properties"].get("name")
        total[name] = total.get(name, 0.0) + float(np.hypot(np.diff(x), np.diff(y)).sum())
    lines, short = [], []
    for f in usable:
        lng, lat = np.array(f["geometry"]["coordinates"]).T
        if bbox and not (lng.max() >= bbox[0] and lng.min() <= bbox[2] and lat.max() >= bbox[1] and lat.min() <= bbox[3]):
            continue
        x, y = TO_UTM.transform(lng, lat)
        line = shapely.LineString(np.column_stack([x, y]))
        (short if total[f["properties"].get("name")] < min_length_m else lines).append(line)
    if touching_m is not None:
        near = shapely.union_all(shapely.buffer(lines, touching_m))
        shapely.prepare(near)
        lines = [s for s in short if near.intersects(s)]
    if not lines:
        return shapely.Polygon()
    return shapely.union_all(shapely.buffer(lines, BUFFER_M))


class Ept:
    def __init__(self, url: str):
        self.url = url
        info = requests.get(url + "ept.json", timeout=60).json()
        self.bounds = info["bounds"]
        self.hier: dict[str, int] = {}
        self._load("0-0-0-0")

    def _load(self, key: str):
        self.hier.update(requests.get(f"{self.url}ept-hierarchy/{key}.json", timeout=60).json())

    def node_box(self, key: str):
        d, x, y, _ = map(int, key.split("-"))
        size = (self.bounds[3] - self.bounds[0]) / 2 ** d
        x0, y0 = self.bounds[0] + x * size, self.bounds[1] + y * size
        return shapely.box(x0, y0, x0 + size, y0 + size)

    def nodes(self, area, max_depth: int) -> list[str]:
        """Keys of every node with points, down to max_depth, whose footprint touches area."""
        shapely.prepare(area)
        out, stack = [], ["0-0-0-0"]
        while stack:
            key = stack.pop()
            if key not in self.hier or not area.intersects(self.node_box(key)):
                continue
            if self.hier[key] == -1:  # this subtree's hierarchy lives in its own file
                self._load(key)
            if self.hier[key] > 0:
                out.append(key)
            d, x, y, z = map(int, key.split("-"))
            if d < max_depth:
                stack += [f"{d + 1}-{2 * x + i}-{2 * y + j}-{2 * z + k}" for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        return out

    def deck_points(self, key: str, area) -> np.ndarray:
        """Class 17 points of one node that fall inside area, as an (n, 3) array of x, y, z."""
        for attempt in range(4):
            try:
                resp = requests.get(f"{self.url}ept-data/{key}.laz", timeout=120)
                resp.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(2 * (attempt + 1))
        las = laspy.read(io.BytesIO(resp.content))
        keep = np.asarray(las.classification) == DECK_CLASS
        if not keep.any():
            return np.empty((0, 3))
        x, y, z = np.asarray(las.x)[keep], np.asarray(las.y)[keep], np.asarray(las.z)[keep]
        inside = shapely.contains_xy(area, x, y)
        return np.column_stack([x[inside], y[inside], z[inside]])


def thin(xyz: np.ndarray, cell_m: float) -> np.ndarray:
    """One point per grid cell: the cell's center and the median height of the points in it."""
    if len(xyz) == 0:
        return xyz
    cells = np.floor(xyz[:, :2] / cell_m).astype(np.int64)
    order = np.lexsort((xyz[:, 2], cells[:, 1], cells[:, 0]))
    cells, z = cells[order], xyz[order, 2]
    starts = np.flatnonzero(np.r_[True, np.any(cells[1:] != cells[:-1], axis=1)])
    ends = np.r_[starts[1:], len(z)]
    med = np.array([np.median(z[s:e]) for s, e in zip(starts, ends)])
    centers = (cells[starts] + 0.5) * cell_m
    return np.column_stack([centers, med])


def cached_deck_points(ept: "Ept", key: str, area, cache: Path) -> np.ndarray:
    """deck_points, saved to cache/<key>.npy so a rerun skips nodes already read."""
    path = cache / f"{key}.npy"
    if path.exists():
        return np.load(path)
    pts = ept.deck_points(key, area)
    tmp = cache / f"{key}.partial.npy"
    np.save(tmp, pts)
    tmp.replace(path)
    return pts


def read_area(ept: "Ept", area, cache: Path, workers: int, start: float) -> list[np.ndarray]:
    """Deck points of every node touching area, cached per node under cache/."""
    if area.is_empty:
        return []
    keys = ept.nodes(area, DEPTH)
    cache.mkdir(parents=True, exist_ok=True)
    already = sum((cache / f"{k}.npy").exists() for k in keys)
    print(f"{len(keys)} point cloud nodes (depth <= {DEPTH}); {already} already read; {workers} workers", flush=True)
    parts, done, fetched_start = [], 0, time.time()
    with ThreadPoolExecutor(workers) as pool:
        for pts in pool.map(lambda k: cached_deck_points(ept, k, area, cache), keys):
            parts.append(pts)
            done += 1
            if done % PROGRESS_EVERY == 0 or done == len(keys):
                rate = max(done - already, 1) / max(time.time() - fetched_start, 1e-6)
                left = (len(keys) - done) / rate
                print(f"  {done}/{len(keys)} nodes, {time.time() - start:.0f} s elapsed, about {left / 60:.0f} min left",
                      flush=True)
    return parts


def main(bbox: tuple | None = None, out: Path = OUT, workers: int = WORKERS, cache: Path = NODE_CACHE,
         min_length_m: float = MIN_LENGTH_M):
    start = time.time()
    ept = Ept(EPT_URL)
    area = bridge_area(BRIDGES, bbox, min_length_m)
    print(f"Pass 1: bridges of {min_length_m:g} m or more, {area.area / 1e6:.2f} km2 "
          f"(segments buffered {BUFFER_M} m)", flush=True)
    parts = read_area(ept, area, cache, workers, start)
    if min_length_m > 0:
        extra = bridge_area(BRIDGES, bbox, min_length_m, touching_m=TOUCHING_M)
        print(f"Pass 2: shorter segments within {TOUCHING_M} m of those, {extra.area / 1e6:.3f} km2", flush=True)
        parts += read_area(ept, extra, cache / "connected", workers, start)
    xyz = np.vstack(parts) if parts else np.empty((0, 3))
    grid = thin(xyz, CELL_M)
    lng, lat = TO_LL.transform(grid[:, 0], grid[:, 1])
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, lat=np.asarray(lat), lng=np.asarray(lng), z=grid[:, 2].astype(np.float32),
                        source=np.array("2017 NYC Topobathy LiDAR (NOAA 9306), class 17 bridge deck, NAVD88 m"))
    print(f"Done: {len(xyz)} deck points -> {len(grid)} {CELL_M:.0f} m cells -> {out} "
          f"({out.stat().st_size / 1e6:.1f} MB) in {time.time() - start:.0f} s", flush=True)


if __name__ == "__main__":
    # Optional: --bbox min_lng,min_lat,max_lng,max_lat --out path, to try one area first; --workers n;
    # --min-length meters (0 reads every bike-usable bridge).
    args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    bbox = tuple(map(float, args["--bbox"].split(","))) if "--bbox" in args else None
    main(bbox, Path(args["--out"]) if "--out" in args else OUT, int(args.get("--workers", WORKERS)),
         min_length_m=float(args.get("--min-length", MIN_LENGTH_M)))
