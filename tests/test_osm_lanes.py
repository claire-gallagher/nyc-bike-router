"""Offline tests for osm_lanes: OSM tags to DOT facility names, by direction."""

import osm_lanes


def test_a_separate_cycleway_is_protected_both_ways_unless_one_way():
    assert osm_lanes.facilities({"highway": "cycleway"}) == ("Protected", "Protected")
    assert osm_lanes.facilities({"highway": "cycleway", "oneway": "yes"}) == ("Protected", None)
    assert osm_lanes.facilities({"highway": "cycleway", "surface": "gravel"}) == ("Unpaved", "Unpaved")


def test_a_park_path_open_to_bikes_counts_as_car_free():
    assert osm_lanes.facilities({"highway": "footway", "bicycle": "designated"}) == ("Protected", "Protected")
    assert osm_lanes.facilities({"highway": "footway"}) == (None, None)


def test_lanes_on_a_two_way_street_follow_the_side():
    tags = {"highway": "secondary", "cycleway:right": "lane"}
    assert osm_lanes.facilities(tags) == ("Conventional", None)
    assert osm_lanes.facilities({"highway": "secondary", "cycleway:both": "lane"}) == ("Conventional", "Conventional")


def test_a_left_side_lane_on_a_one_way_avenue_runs_with_traffic():
    """Most Manhattan avenue lanes: one-way street, lane on the left."""
    tags = {"highway": "primary", "oneway": "yes", "cycleway:left": "track"}
    assert osm_lanes.facilities(tags) == ("Protected", None)
    contraflow = {"highway": "residential", "oneway": "yes", "cycleway:left": "opposite_lane"}
    assert osm_lanes.facilities(contraflow) == (None, "Conventional")


def test_a_lane_with_a_barrier_is_protected_and_sharrows_are_shared():
    tags = {"highway": "primary", "cycleway:right": "lane", "cycleway:right:separation": "flex_post"}
    assert osm_lanes.facilities(tags)[0] == "Protected"
    assert osm_lanes.tier_of({"highway": "residential", "cycleway": "shared_lane"}) == "shared"
    assert osm_lanes.tier_of({"highway": "residential"}) == "none"
