"""Offline tests for places.py: query cleanup and how Geoclient and Pelias results are combined."""

import pytest

import geoclient
import places
import stadia


@pytest.mark.parametrize("raw, cleaned", [
    ("Bethesda Fountain, Central Park, New York, NY", "Bethesda Fountain, Central Park"),
    ("Pier 25, New York, NY 10013", "Pier 25 10013"),
    ("2 Broadway, Manhattan", "2 Broadway, Manhattan"),  # borough kept: it disambiguates across the city
    ("Little Island", "Little Island"),
    ("Riverside Dr & W 96 St, NYC", "Riverside Dr & W 96 St"),
])
def test_clean_query(raw, cleaned):
    assert places.clean_query(raw) == cleaned


@pytest.fixture
def sources(monkeypatch):
    found = {"geoclient": [], "pelias": []}
    monkeypatch.setattr(geoclient, "search", lambda q: found["geoclient"])
    monkeypatch.setattr(stadia, "search_places", lambda q, limit, near=None: found["pelias"])
    places._first_hit.cache_clear()
    return found


PELIAS = {"label": "The Battery, New York, NY, USA", "name": "The Battery", "lat": 40.7033, "lng": -74.017, "layer": "venue"}
GEOCLIENT = {"name": "Riverside Drive & West 96 Street, Manhattan 10025", "lat": 40.796, "lng": -73.975,
             "type": "intersection", "source": "NYC Geoclient"}


def test_geoclient_matches_come_first(sources):
    sources["geoclient"], sources["pelias"] = [GEOCLIENT], [PELIAS]
    found = places.find_places("Riverside Dr & W 96 St")
    assert [c["source"] for c in found] == ["NYC Geoclient", "OpenStreetMap (Pelias)"]
    assert found[1]["type"] == "venue"


def test_geoclient_failure_falls_back_to_pelias(sources, monkeypatch):
    def broken(q):
        raise geoclient.GeoclientError("HTTP 503")
    monkeypatch.setattr(geoclient, "search", broken)
    sources["pelias"] = [PELIAS]
    assert places.resolve("The Battery")["name"] == "The Battery, New York, NY, USA"


def test_resolve_latlng_without_lookup(sources):
    assert places.resolve("40.7681, -73.9819") == {"name": "40.7681, -73.9819", "lat": 40.7681, "lng": -73.9819}


def test_resolve_not_found_is_actionable(sources):
    with pytest.raises(stadia.MapsError, match="find_place"):
        places.resolve("Nowhere Plaza")


def test_results_outside_service_area_are_dropped(sources):
    hoboken_ny_typo = {"label": "Somewhere, NY", "name": "x", "lat": 40.95, "lng": -73.97, "layer": "venue"}
    sources["pelias"] = [hoboken_ny_typo, PELIAS]
    assert [c["name"] for c in places.find_places("x")] == ["The Battery, New York, NY, USA"]


def test_latlng_outside_service_area_is_rejected(sources):
    with pytest.raises(stadia.MapsError, match="outside the area"):
        places.resolve("40.30, -74.05")  # Monmouth County, NJ


def test_resolve_stops_at_first_source_and_caches(sources, monkeypatch):
    calls = []
    monkeypatch.setattr(geoclient, "search", lambda q: calls.append("geoclient") or [GEOCLIENT])
    monkeypatch.setattr(stadia, "search_places", lambda q, limit, near=None: calls.append("pelias") or [PELIAS])
    places.resolve("Riverside Dr & W 96 St")
    places.resolve("Riverside Dr & W 96 St")
    assert calls == ["geoclient"]  # Pelias never asked; second lookup came from the cache


BOROUGH = {"label": "Manhattan, NY, USA", "name": "Manhattan", "lat": 40.777, "lng": -73.9676, "layer": "borough"}
HOOD = {"label": "Chelsea, Manhattan, NY, USA", "name": "Chelsea", "lat": 40.746, "lng": -74.001, "layer": "neighbourhood"}


def test_a_borough_center_is_never_a_place(sources):
    # Pelias answered "Union Square, Manhattan" with the center of Manhattan, which is in Central Park.
    sources["pelias"] = [BOROUGH]
    with pytest.raises(stadia.MapsError, match="find_place"):
        places.resolve("Union Square, Manhattan")
    assert places.find_places("Union Square, Manhattan") == []


def test_a_neighborhood_is_offered_labeled_but_not_picked_silently(sources):
    sources["pelias"] = [HOOD]
    with pytest.raises(stadia.MapsError):
        places.resolve("Chelsea")
    [c] = places.find_places("Chelsea")
    assert "center point" in c["note"]


def test_stops_are_ranked_by_distance_from_the_route(monkeypatch):
    """Columbus Circle to Chelsea Piers via the river: a cafe on the greenway beats one on the straight line."""
    def venue(name, lat, lng, layer="venue"):
        return {"label": f"{name}, New York, NY, USA", "name": name, "lat": lat, "lng": lng, "layer": layer}

    asked = {}

    def search(q, limit, near=None):
        asked.update(q=q, near=near)
        return [venue("Straight Line Coffee", 40.7574, -73.9950), venue("Greenway Coffee", 40.7574, -74.0010),
                venue("Far East Coffee", 40.7527, -73.9772), venue("Coffee Street", 40.7600, -73.9900, layer="street")]
    monkeypatch.setattr(stadia, "search_places", search)
    origin, destination = "40.7681,-73.9819", "40.7466,-74.0080"
    route = [(40.7681, -73.9819), (40.7720, -73.9930), (40.7466, -74.0080)]  # west to the river, then down it
    found = places.find_stops_on_the_way("coffee", origin, destination, route)
    assert [c["name"].split(",")[0] for c in found] == ["Greenway Coffee", "Straight Line Coffee"]  # far one, street dropped
    assert found[0]["off_route_m"] < 100 < 400 < found[1]["off_route_m"]
    assert asked["near"][2] >= 2  # searched around the whole route, in whole km
    # Without a route, the straight line stands in for it.
    plain = places.find_stops_on_the_way("coffee", origin, destination)
    assert plain[0]["name"].startswith("Straight Line Coffee")


def test_find_place_reports_distance_from_the_route(monkeypatch):
    import json
    import tools
    monkeypatch.setattr(tools, "_route_without_stop", lambda o, d: [(40.76, -73.99), (40.75, -74.0)])
    monkeypatch.setattr(places, "find_stops_on_the_way", lambda q, o, d, route: [
        {"name": "On The Way Coffee", "lat": 40.758, "lng": -73.993, "type": "venue",
         "source": "OpenStreetMap (Pelias)", "off_route_m": 40}] if route else [])
    out = json.loads(tools.find_place("coffee", "Columbus Circle", "Chelsea Piers"))
    assert out["candidates"][0]["off_route_m"] == 40 and out["candidates"][0]["use_as"] == "40.758000,-73.993000"
    monkeypatch.setattr(places, "find_stops_on_the_way", lambda q, o, d, route: [])
    assert "near the trip" in tools.find_place("coffee", "A", "B")  # an error the model can act on


def test_a_stop_passed_back_as_coordinates_keeps_its_name():
    use_as = places.remember_name(40.75222, -74.001701, "Think Coffee, New York, NY, USA")
    assert places.resolve(use_as)["name"] == "Think Coffee" and "kind" not in places.resolve(use_as)
    stop = places.remember_name(40.76018, -73.99113, "Gregorys Coffee, New York, NY, USA", stop=True)
    assert places.resolve(stop) == {"name": "Gregorys Coffee", "lat": 40.76018, "lng": -73.99113, "kind": "stop"}


def test_an_intersection_is_not_searched_as_a_stop(monkeypatch):
    import tools
    monkeypatch.setattr(places, "find_stops_on_the_way", lambda *a: pytest.fail("searched for venues"))
    monkeypatch.setattr(places, "find_places", lambda q: [GEOCLIENT])
    assert "Riverside Drive" in tools.find_place("Riverside Dr & W 96 St", "Columbus Circle", "Chelsea Piers")
