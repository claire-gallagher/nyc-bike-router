"""Citi Bike dock lookup from the live GBFS feed. STUB.

GBFS is a standard format, so another bike-share system plugs in by changing the discovery URL.
Trip shape: walk to a nearby dock with bikes available, ride, dock near the destination with open
slots, walk the rest. Staten Island has no Citi Bike, so riders there get routes without dock legs.

Feeds (from the discovery file; verify the current URLs before relying on them):
  discovery:           https://gbfs.citibikenyc.com/gbfs/gbfs.json
  station_information: static: id, name, lat/lon, capacity
  station_status:      live: num_bikes_available, num_docks_available, is_renting, is_returning
"""

GBFS_DISCOVERY_URL = "https://gbfs.citibikenyc.com/gbfs/gbfs.json"
MAX_WALK_M = 500  # TODO: make this a survey answer
STATUS_TTL_S = 60  # GBFS feeds update about once a minute; cache no longer than that


def stations() -> list[dict]:
    """Static station list: {id, name, lat, lng, capacity}. TODO: fetch and cache station_information."""
    raise NotImplementedError


def status() -> dict[str, dict]:
    """Live status by station id: {bikes, docks, renting, returning}. TODO: fetch station_status."""
    raise NotImplementedError


def nearest_with_bikes(lat: float, lng: float, limit: int = 3) -> list[dict]:
    """Docks within MAX_WALK_M of a start point that have a bike to rent, nearest first. TODO."""
    raise NotImplementedError


def nearest_with_docks(lat: float, lng: float, limit: int = 3) -> list[dict]:
    """Docks within MAX_WALK_M of a destination that have an open slot, nearest first. TODO."""
    raise NotImplementedError
