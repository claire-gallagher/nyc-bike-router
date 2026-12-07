"""Citi Bike dock lookup from the live GBFS feed.

GBFS is a standard format, so another bike-share system plugs in by changing the discovery URL.
Trip shape: the rider finds a bike near the start in the Citi Bike app, rides, docks near the
destination where there are open slots, and walks the rest. Only the end dock is planned here: the
app shows where bikes are, but not where there will be room to dock. Staten Island has no Citi Bike,
so riders there get no docks and are told so.

Feed URLs come from the discovery file (today they point at gbfs.lyft.com):
  station_information: static: id, name, lat/lon, capacity      (cached STATIONS_TTL_S)
  station_status:      live: open docks, installed/returning flags (cached STATUS_TTL_S, at most 60 s)
"""

import math
import threading
import time
from datetime import datetime, timezone

import requests

GBFS_DISCOVERY_URL = "https://gbfs.citibikenyc.com/gbfs/gbfs.json"
MAX_WALK_M = 500  # straight-line distance to a dock. TODO: make this a survey answer
STATUS_TTL_S = 60  # GBFS feeds update about once a minute; cache no longer than that
STATIONS_TTL_S = 3600  # the station list changes rarely
DISCOVERY_TTL_S = 86400


class CitiBikeError(Exception):
    """The Citi Bike feed could not be read. The message says what to do about it."""


_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def _fetch(url: str, ttl_s: float) -> dict:
    """GET a GBFS JSON document, reusing a cached copy younger than ttl_s."""
    with _lock:
        hit = _cache.get(url)
        if hit and time.time() - hit[0] < ttl_s:
            return hit[1]
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as e:
        raise CitiBikeError(f"The Citi Bike feed is unavailable right now ({e}). "
                            "Plan the route for the rider's own bike instead (use_bike_share=false).") from e
    with _lock:
        _cache[url] = (time.time(), data)
    return data


def _feed_url(name: str) -> str:
    feeds = _fetch(GBFS_DISCOVERY_URL, DISCOVERY_TTL_S)["data"]["en"]["feeds"]
    for f in feeds:
        if f["name"] == name:
            return f["url"]
    raise CitiBikeError(f"The Citi Bike feed has no {name} file.")


def stations() -> list[dict]:
    """Static station list: {id, name, lat, lng, capacity}."""
    data = _fetch(_feed_url("station_information"), STATIONS_TTL_S)
    return [{"id": s["station_id"], "name": s["name"], "lat": s["lat"], "lng": s["lon"], "capacity": s.get("capacity")}
            for s in data["data"]["stations"]]


def status() -> tuple[dict[str, dict], str]:
    """Live status by station id, and when the feed was last updated (ISO time, UTC)."""
    data = _fetch(_feed_url("station_status"), min(STATUS_TTL_S, 60))
    out = {}
    for s in data["data"]["stations"]:
        out[s["station_id"]] = {
            "docks": s.get("num_docks_available", 0),
            "open": bool(s.get("is_installed")),
            "returning": bool(s.get("is_returning")),
        }
    as_of = datetime.fromtimestamp(data.get("last_updated", time.time()), timezone.utc).isoformat(timespec="seconds")
    return out, as_of


def _straight_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def _nearest(lat: float, lng: float, ok, limit: int, max_walk_m: float) -> list[dict]:
    live, as_of = status()
    found = []
    for s in stations():
        st = live.get(s["id"])
        if not st or not st["open"] or not ok(st):
            continue
        d = _straight_m(lat, lng, s["lat"], s["lng"])
        if d <= max_walk_m:
            found.append({**s, **st, "straight_m": round(d), "as_of": as_of})
    return sorted(found, key=lambda s: s["straight_m"])[:limit]


def nearest_with_docks(lat: float, lng: float, limit: int = 3, max_walk_m: float = MAX_WALK_M) -> list[dict]:
    """Docks within max_walk_m (straight line) of a destination that have an open slot, nearest first."""
    return _nearest(lat, lng, lambda st: st["returning"] and st["docks"] > 0, limit, max_walk_m)
