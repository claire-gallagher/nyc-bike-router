"""Offline eval: does the route fit the survey, and how does it compare with plain routing and Google?

  A. Baselines: for each trip in trips.jsonl, this app's route for two riders (a cautious new rider
     and a default one) against plain bike routing and Google's bicycle route, all scored by
     evals/score.py against that rider's climb limit.
  B. Survey sweeps: one survey slider at a time from 1 to 5 (the others at 3). Does the route change,
     and does it move the way the slider promises?
  C. Agents: a few trips through the live planner and critic: rounds, send-backs, time, and whether
     the final route meets the rider's limit.

A and B call routing and the data layers but no model; C calls Gemini. Results go to
evals/results/ (results.json, report.md, report.html); the app serves the report at /evals.

Run: uv run evals/run_evals.py [--parts A,B,C] [--trips t01,t02]
"""

import argparse
import asyncio
import json
import statistics
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import bike_lanes  # noqa: E402
import rider_profile  # noqa: E402
import grade  # noqa: E402
import tools  # noqa: E402
from baselines import BaselineUnavailable, google, plain  # noqa: E402
from score import STEEPEST_AT_PCT, climb_m, overlap, score_analysis  # noqa: E402

HERE = Path(__file__).resolve().parent
TRIPS = HERE / "trips.jsonl"
RESULTS = HERE / "results"
RIDERS = {  # survey answers for part A
    "new rider": {"elevation": 1, "speed": 2, "scenery": 3},
    "default": {"elevation": 3, "speed": 3, "scenery": 3},
    # Not in a hurry and wants it green: the app may go out of its way through a park or greenway.
    "scenic explorer": {"elevation": 3, "speed": 1, "scenery": 5},
}
SLIDERS = ["elevation", "speed", "scenery"]
# What moving each slider from 1 to 5 promises, as (metric, direction, tolerance): the route at 5
# should not be better on that metric than the route at 1, within the tolerance.
PROMISES = {
    "elevation": [("steepest_climb_pct", "up", 0.3), ("climb_m", "up", 2.0)],  # more hills allowed
    "speed": [("miles", "down", 0.02)],  # in a hurry: no longer
    "scenery": [("scenery_index", "up", 0.01)],  # greener
}
AGENT_TRIPS = ["t01", "t02", "t03", "t04", "t10"]
WORKERS = 4


def score_overlap_m():
    from score import OVERLAP_M
    return OVERLAP_M


def _mean(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def load_trips(only: list[str] | None = None) -> list[dict]:
    trips = [json.loads(line) for line in TRIPS.read_text().splitlines() if line.strip()]
    return [t for t in trips if not only or t["id"] in only]


def survey_profile(answers: dict) -> rider_profile.RiderProfile:
    return rider_profile.from_survey(rider_profile.SurveyAnswers(use_bike_share=False, **answers))


def _where(p: dict) -> str:
    return f"{p['lat']},{p['lng']}"


def ours(trip: dict, answers: dict, lanes) -> dict:
    """The app's top route for these survey answers (own bike), scored at the survey's climb limit."""
    profile = survey_profile(answers)
    token = tools.PROFILE.set(profile)
    try:
        out = json.loads(tools.plan_bike_route(_where(trip["origin"]), _where(trip["destination"])))
    finally:
        tools.PROFILE.reset(token)
    if "error" in out:
        return {"error": out["error"]}
    best = out["routes"][0]
    record = tools.ROUTES[best["route_id"]]
    return {**score_analysis(record["analysis"], profile.max_uphill_pct, lanes),
            "_points": record["analysis"].points,  # for overlap; not saved
            "minutes": best["minutes"], "route": "/".join(best["streets_in_order"][:12]),
            "green_detour": (best.get("green_detour") or {}).get("through")}


def baseline(kind: str, trip: dict, limit: float, lanes) -> dict:
    try:
        r = plain(trip["origin"], trip["destination"]) if kind == "plain" else \
            google(trip["id"], trip["origin"], trip["destination"])
    except BaselineUnavailable as e:
        return {"error": str(e)}
    a = grade.analyze_route(r["steps"])
    return {**score_analysis(a, limit, lanes), "_points": a.points, "minutes": round(r["duration_s"] / 60)}


# --- A: baselines ---

def part_a(trips: list[dict], lanes) -> dict:
    rows = []

    def one(trip):
        out = []
        for rider, answers in RIDERS.items():
            limit = survey_profile(answers).max_uphill_pct
            for system in ("this app", "plain routing", "Google"):
                if system == "this app":
                    m = ours(trip, answers, lanes)
                else:
                    m = baseline("plain" if system == "plain routing" else "google", trip, limit, lanes)
                out.append({"trip": trip["id"], "rider": rider, "limit": limit, "system": system, **m})
        for r in out:  # how much of each route runs on Google's route for the same rider
            g = next((x for x in out if x["rider"] == r["rider"] and x["system"] == "Google"), None)
            if g and "_points" in g and "_points" in r and r["system"] != "Google":
                r["overlap_google"] = overlap(r["_points"], g["_points"])
        for r in out:
            r.pop("_points", None)
        return out

    with ThreadPoolExecutor(WORKERS) as pool:
        for out in pool.map(one, trips):
            rows += out
    summary = []
    for rider in RIDERS:
        for system in ("this app", "plain routing", "Google"):
            ok = [r for r in rows if r["rider"] == rider and r["system"] == system and "error" not in r]
            if not ok:
                summary.append({"rider": rider, "system": system, "trips": 0})
                continue
            summary.append({
                "rider": rider, "system": system, "trips": len(ok),
                "meets_limit": sum(r["meets_limit"] for r in ok) / len(ok),
                "long_climbs_over_limit": sum(r["long_climbs_over_limit"] for r in ok),
                "steepest_climb_pct": statistics.mean(r["steepest_climb_pct"] for r in ok),
                "climb_m": statistics.mean(r["climb_m"] for r in ok),
                "protected_share": statistics.mean(r["protected_share"] for r in ok),
                "no_lane_share": statistics.mean(r["no_lane_share"] for r in ok),
                "scenery_index": _mean(r["scenery_index"] for r in ok),
                "park_or_greenway": _mean(max(r["park_share"] or 0, r["greenway_share"] or 0) for r in ok
                                          if r["park_share"] is not None),
                "green_detours": sum(bool(r.get("green_detour")) for r in ok),
                "overlap_google": _mean(r.get("overlap_google") for r in ok),
                "miles": statistics.mean(r["miles"] for r in ok),
            })
    return {"rows": rows, "summary": summary}


# --- B: survey sweeps ---

def part_b(trips: list[dict], lanes) -> dict:
    configs = {}
    for slider in SLIDERS:
        for v in range(1, 6):
            answers = {"elevation": 3, "speed": 3, "scenery": 3, slider: v}
            configs[tuple(sorted(answers.items()))] = answers
    jobs = [(t, k, a) for t in trips for k, a in configs.items()]
    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(lambda j: ours(j[0], j[2], lanes), jobs))
        googles = dict(zip([t["id"] for t in trips],
                           pool.map(lambda t: baseline("google", t, 7.0, lanes), trips)))
    by = {(t["id"], k): r for (t, k, _), r in zip(jobs, results)}
    for (t, _, _), r in zip(jobs, results):
        g = googles[t["id"]]
        if "_points" in r and "_points" in g:
            r["overlap_google"] = overlap(r["_points"], g["_points"])
            r["google"] = {m: g.get(m) for m in VS_GOOGLE_METRICS}
    for r in [*results, *googles.values()]:
        r.pop("_points", None)

    rows, summary = [], []
    for slider in SLIDERS:
        changed = kept = 0
        checks = {m: {"held": 0, "broken": 0} for m, _, _ in PROMISES[slider]}
        for t in trips:
            series = []
            for v in range(1, 6):
                answers = {"elevation": 3, "speed": 3, "scenery": 3, slider: v}
                r = by[(t["id"], tuple(sorted(answers.items())))]
                series.append(r)
                rows.append({"slider": slider, "value": v, "trip": t["id"], **r})
            if any("error" in r for r in series):
                continue
            if len({r["route"] for r in series}) > 1:
                changed += 1
            else:
                kept += 1
            for metric, direction, tol in PROMISES[slider]:
                lo, hi = series[0][metric], series[-1][metric]
                if lo is None or hi is None:
                    continue
                held = hi >= lo - tol if direction == "up" else hi <= lo + tol
                checks[metric]["held" if held else "broken"] += 1
        means = {v: {} for v in range(1, 6)}
        for v in range(1, 6):
            ok = [r for r in rows if r["slider"] == slider and r["value"] == v and "error" not in r]
            for metric in ("steepest_climb_pct", "climb_m", "miles", "minutes", "protected_share", "scenery_index", "park_share"):
                vals = [r[metric] for r in ok if r.get(metric) is not None]
                means[v][metric] = statistics.mean(vals) if vals else None
            if slider == "elevation":
                means[v]["meets_limit"] = sum(r["meets_limit"] for r in ok) / len(ok) if ok else None
            means[v]["overlap_google"] = _mean(r.get("overlap_google") for r in ok)
        summary.append({"slider": slider, "route_changed": changed, "route_same": kept,
                        "promises": checks, "means": means, "vs_google": vs_google(rows, slider)})
    return {"rows": rows, "summary": summary}


# What each slider is about, for the comparison with Google: the measures it should move.
SLIDER_METRICS = {
    "elevation": ["climb_m", "steepest_climb_pct", "protected_share"],
    "speed": ["miles", "minutes", "protected_share"],
    "scenery": ["scenery_index", "park_share", "protected_share"],
}
VS_GOOGLE_METRICS = ["climb_m", "steepest_climb_pct", "protected_share", "miles", "minutes", "scenery_index",
                     "park_share"]
DIFFERENT_BELOW = 0.8  # a route is "different from Google's" when less than this share of it runs on Google's


def vs_google(rows: list[dict], slider: str) -> list[dict]:
    """For a slider at each end (1 and 5): how much the routes overlap Google's, on how many trips they
    are mostly different, and on those trips this app's routes against Google's on the slider's measures."""
    out = []
    for v in (1, 3, 5):
        ok = [r for r in rows if r["slider"] == slider and r["value"] == v and r.get("overlap_google") is not None]
        diff = [r for r in ok if r["overlap_google"] < DIFFERENT_BELOW]
        out.append({
            "value": v, "trips": len(ok), "overlap_google": _mean(r["overlap_google"] for r in ok),
            "different": len(diff),
            "on_different": {m: {"this app": _mean(r.get(m) for r in diff),
                                 "Google": _mean(r["google"].get(m) for r in diff)} for m in SLIDER_METRICS[slider]},
            "examples": [{"trip": r["trip"], "overlap_google": r["overlap_google"], "route": r.get("route", ""),
                          **{m: [r.get(m), r["google"].get(m)] for m in SLIDER_METRICS[slider]}}
                         for r in sorted(diff, key=lambda r: r["overlap_google"])[:3]],
        })
    return out


# --- D: elevation sources on bridges ---

def _bridge_elevations(points):
    """Elevation along a route three ways: the raw 10 m bare-earth model (which follows the water or
    ground under a bridge), a straight ramp across each bridge (what a city without LiDAR gets), and
    the app's LiDAR deck heights."""
    import bridges
    import elevation

    raw = elevation.load_dem().sample(points)
    mask = bridges.bridge_mask(points)
    return {"10 m model only": raw,
            "straight ramp on bridges": bridges.smooth_bridges(raw, mask, None),
            "LiDAR bridge decks": bridges.smooth_bridges(raw, mask, bridges.deck_heights(points, mask))}


def part_d(trips: list[dict], lanes) -> dict:
    """For every trip whose route (default survey, own bike) crosses a bridge: the same route scored
    with each elevation source. Differences come from the bridges alone."""
    import bridges

    answers = RIDERS["default"]
    limit = survey_profile(answers).max_uphill_pct
    rows = []
    for trip in trips:
        token = tools.PROFILE.set(survey_profile(answers))
        try:
            out = json.loads(tools.plan_bike_route(_where(trip["origin"]), _where(trip["destination"])))
        finally:
            tools.PROFILE.reset(token)
        if "error" in out:
            continue
        steps = tools.ROUTES[out["routes"][0]["route_id"]]["route"]["steps"]
        points = grade.analyze_route(steps, lambda pts: [0.0] * len(pts)).points
        crossed = bridges.crossings(points)
        if not crossed:
            continue
        for source, z in _bridge_elevations(points).items():
            a = grade.analyze_route(steps, lambda pts, z=z: z)
            m = score_analysis(a, limit, lanes)
            rows.append({"trip": trip["id"], "source": source,
                         "bridges": ", ".join(sorted({c.get("name") or "unnamed" for c in crossed})),
                         "lidar_coverage": round(statistics.mean(c["deck_coverage"] for c in crossed), 2),
                         **{k: m[k] for k in ("steepest_climb_pct", "climb_m", "long_climbs_over_limit", "meets_limit")},
                         "possible_artifacts": sum(s.possible_artifact for s in grade.find_stretches(a, limit))})
    summary = []
    for source in ("10 m model only", "straight ramp on bridges", "LiDAR bridge decks"):
        ok = [r for r in rows if r["source"] == source]
        if ok:
            summary.append({"source": source, "trips": len(ok),
                            "steepest_climb_pct": _mean(r["steepest_climb_pct"] for r in ok),
                            "climb_m": _mean(r["climb_m"] for r in ok),
                            "possible_artifacts": sum(r["possible_artifacts"] for r in ok),
                            "meets_limit": sum(r["meets_limit"] for r in ok)})
    return {"rows": rows, "summary": summary}


# --- E: lane data, NYC DOT vs OpenStreetMap ---

def _lane_compare(points, dist, dot, osm) -> dict:
    """Length by (DOT tier, OSM tier) along one route, both matched by the same code."""
    a, b = dot.match(points), osm.match(points)
    out: dict = {}
    for i in range(len(points) - 1):
        key = f"{a[i]}|{b[i]}"
        out[key] = out.get(key, 0.0) + dist[i + 1] - dist[i]
    return out


def part_e(trips: list[dict], lanes) -> dict:
    """Every route from part A's systems for the default rider (this app, plain routing, Google), with
    its lane tier at each point read from DOT's map and from OSM's, matched the same way."""
    import osm_lanes

    osm = osm_lanes.load()
    if osm is None or lanes is None:
        return {"error": "needs data/bike_lanes_nyc.geojson and data/osm_lanes_nyc.geojson (scripts/prep_osm_lanes.py)"}
    answers = RIDERS["default"]
    limit = survey_profile(answers).max_uphill_pct
    totals: dict = {}
    rows = []
    for trip in trips:
        for system in ("this app", "plain routing", "Google"):
            if system == "this app":
                token = tools.PROFILE.set(survey_profile(answers))
                try:
                    out = json.loads(tools.plan_bike_route(_where(trip["origin"]), _where(trip["destination"])))
                finally:
                    tools.PROFILE.reset(token)
                if "error" in out:
                    continue
                a = tools.ROUTES[out["routes"][0]["route_id"]]["analysis"]
            else:
                try:
                    r = plain(trip["origin"], trip["destination"]) if system == "plain routing" else \
                        google(trip["id"], trip["origin"], trip["destination"])
                except BaselineUnavailable:
                    continue
                a = grade.analyze_route(r["steps"], lambda pts: [0.0] * len(pts))
            pairs = _lane_compare(a.points, a.dist_m, lanes, osm)
            total = sum(pairs.values()) or 1
            same = sum(m for k, m in pairs.items() if k.split("|")[0] == k.split("|")[1])
            share = lambda side, tier: sum(m for k, m in pairs.items() if k.split("|")[side] == tier) / total  # noqa: E731
            rows.append({"trip": trip["id"], "system": system, "km": round(total / 1000, 2),
                         "agree": round(same / total, 3),
                         "protected_dot": round(share(0, "protected"), 3), "protected_osm": round(share(1, "protected"), 3),
                         "no_lane_dot": round(share(0, "none"), 3), "no_lane_osm": round(share(1, "none"), 3)})
            for k, m in pairs.items():
                totals[k] = totals.get(k, 0.0) + m
    grand = sum(totals.values()) or 1
    tiers = ["protected", "painted", "shared", "unpaved", "none"]
    matrix = {d: {o: round(totals.get(f"{d}|{o}", 0.0) / grand, 4) for o in tiers} for d in tiers}
    return {"rows": rows, "matrix": matrix, "km": round(grand / 1000, 1),
            "agree": round(sum(matrix[t][t] for t in tiers), 3),
            "protected_dot": round(sum(matrix["protected"].values()), 3),
            "protected_osm": round(sum(matrix[d]["protected"] for d in tiers), 3),
            "no_lane_dot": round(sum(matrix["none"].values()), 3),
            "no_lane_osm": round(sum(matrix[d]["none"] for d in tiers), 3)}


# --- F: street elevation, USGS 10 m vs 1 m LiDAR ---

# The 2017 NYC LiDAR bare-earth DEM (1 ft), streamed from NOAA's cloud-optimized copy: only small
# windows along each route are read. The same survey Project 1 (rollerblade-router) used, averaged
# to 1 m the same way, so curbs and gutters don't add noise.
LIDAR_DEM = ("/vsicurl/https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/dem/"
             "NYC_topobathy_BE_DEM_2017_9307/NYC_topobathy_BE_DEM_2017_m9307_EPSG-6539.vrt")
US_FT = 1200 / 3937  # meters per US survey foot (the DEM is in feet, EPSG:6539)
LIDAR_CHUNK = 60  # route points per window read (~300 m)
LIMITS = (3.0, 5.0, 7.0)  # the survey's climb limits: hills 1 (with notes), hills 2, hills 3


def lidar_elevations(points):
    """Elevation in meters at each (lat, lng) from the 1 m-averaged LiDAR DEM, or None over no data."""
    import math
    import os

    import numpy as np
    import rasterio
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds

    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.vrt",
                      GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
                      GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="2")
    out = []
    with rasterio.open(LIDAR_DEM) as src:
        to_src = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
        px = 1.0 / US_FT  # a 1 m cell, in feet
        for k in range(0, len(points), LIDAR_CHUNK):
            chunk = points[k:k + LIDAR_CHUNK]
            xs, ys = to_src.transform([p[1] for p in chunk], [p[0] for p in chunk])
            left, bottom = math.floor(min(xs) / px) * px - 2 * px, math.floor(min(ys) / px) * px - 2 * px
            right, top = math.ceil(max(xs) / px) * px + 2 * px, math.ceil(max(ys) / px) * px + 2 * px
            w, h = round((right - left) / px), round((top - bottom) / px)
            grid = src.read(1, window=from_bounds(left, bottom, right, top, transform=src.transform),
                            out_shape=(h, w), resampling=Resampling.average, masked=True, boundless=True)
            grid = grid.filled(np.nan) * US_FT
            for x, y in zip(xs, ys):  # bilinear between 1 m cell centers
                c, r = (x - left) / px - 0.5, (top - y) / px - 0.5
                c0, r0 = math.floor(c), math.floor(r)
                if not (0 <= c0 < w - 1 and 0 <= r0 < h - 1):
                    out.append(None)
                    continue
                fc, fr = c - c0, r - r0
                q = grid[r0:r0 + 2, c0:c0 + 2]
                v = (q[0, 0] * (1 - fc) * (1 - fr) + q[0, 1] * fc * (1 - fr)
                     + q[1, 0] * (1 - fc) * fr + q[1, 1] * fc * fr)
                out.append(None if np.isnan(v) else float(v))
    return out


def _climbs(a, limit):
    """Real climbs sustained over the limit for grade.RIDE_WINDOW_M: the ones that fail a route."""
    return [s for s in grade.find_stretches(a, limit) if not s.possible_artifact and not grade.is_walkable_climb(s)]


SAME_CLIMB_M = 50  # two models place the same hill a few dozen meters apart: within this, it's one climb


def _missed(found, other):
    """Climbs in found with no climb in other overlapping them (within SAME_CLIMB_M)."""
    return [s for s in found
            if not any(o.start_m - SAME_CLIMB_M < s.end_m and s.start_m < o.end_m + SAME_CLIMB_M for o in other)]


def _street_route(steps, lanes, limit_for_score=7.0):
    """One route scored with both elevation sources. Bridges get the same LiDAR deck heights in both,
    so differences come from the streets."""
    import bridges
    import elevation

    points = grade.analyze_route(steps, lambda pts: [0.0] * len(pts)).points
    mask = bridges.bridge_mask(points)
    deck = bridges.deck_heights(points, mask)
    usgs = bridges.smooth_bridges(elevation.load_dem().sample(points), mask, deck)
    lidar = bridges.smooth_bridges(lidar_elevations(points), mask, deck)
    a10 = grade.analyze_route(steps, lambda pts: usgs)
    a1 = grade.analyze_route(steps, lambda pts: lidar)
    diffs = [abs(u - l) for u, l in zip(usgs, lidar) if u is not None and l is not None]
    row = {"km": round(a10.dist_m[-1] / 1000, 2) if a10.dist_m else 0,
           "mean_abs_diff_m": round(statistics.mean(diffs), 2) if diffs else None,
           "max_abs_diff_m": round(max(diffs), 1) if diffs else None,
           "lidar_coverage": round(len(diffs) / len(points), 3) if points else 0}
    for name, a in (("usgs", a10), ("lidar", a1)):
        row[f"steepest_{name}"] = grade.steepest_climb(a, STEEPEST_AT_PCT)[0]
        row[f"climb_m_{name}"] = climb_m(a)
    for limit in LIMITS:
        c10, c1 = _climbs(a10, limit), _climbs(a1, limit)
        key = f"{limit:g}"
        row[f"climbs_usgs_{key}"], row[f"climbs_lidar_{key}"] = len(c10), len(c1)
        row[f"missed_by_usgs_{key}"] = [f"{s.street} ({s.sustained_grade_pct:.1f}%, mile {s.start_m / 1609.34:.2f})"
                                        for s in _missed(c1, c10)]
        row[f"false_in_usgs_{key}"] = len(_missed(c10, c1))
        row[f"verdict_differs_{key}"] = (not c10) != (not c1)
    return row


def part_f(trips: list[dict], lanes) -> dict:
    """This app's route (default survey, own bike) and Google's for every trip, graded with USGS 10 m
    (what the app uses) and with 1 m LiDAR. How often does 10 m miss a climb LiDAR finds, or invent one?"""
    answers = RIDERS["default"]
    jobs = []
    for trip in trips:
        token = tools.PROFILE.set(survey_profile(answers))
        try:
            out = json.loads(tools.plan_bike_route(_where(trip["origin"]), _where(trip["destination"])))
        finally:
            tools.PROFILE.reset(token)
        if "error" not in out:
            jobs.append((trip["id"], "this app", tools.ROUTES[out["routes"][0]["route_id"]]["route"]["steps"]))
        try:
            jobs.append((trip["id"], "Google", google(trip["id"], trip["origin"], trip["destination"])["steps"]))
        except BaselineUnavailable:
            pass

    def one(job):
        trip_id, system, steps = job
        try:
            return {"trip": trip_id, "system": system, **_street_route(steps, lanes)}
        except Exception as e:  # a failed stream is reported, not filled in
            return {"trip": trip_id, "system": system, "error": f"{type(e).__name__}: {str(e)[:150]}"}

    with ThreadPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(one, jobs))
    ok = [r for r in rows if "error" not in r]
    summary = {"routes": len(rows), "errors": len(rows) - len(ok), "km": round(sum(r["km"] for r in ok), 1),
               "mean_abs_diff_m": _mean(r["mean_abs_diff_m"] for r in ok),
               "steepest_usgs": _mean(r["steepest_usgs"] for r in ok),
               "steepest_lidar": _mean(r["steepest_lidar"] for r in ok),
               "climb_m_usgs": _mean(r["climb_m_usgs"] for r in ok),
               "climb_m_lidar": _mean(r["climb_m_lidar"] for r in ok), "by_limit": {}}
    for limit in LIMITS:
        key = f"{limit:g}"
        summary["by_limit"][key] = {
            "climbs_usgs": sum(r[f"climbs_usgs_{key}"] for r in ok),
            "climbs_lidar": sum(r[f"climbs_lidar_{key}"] for r in ok),
            "missed_by_usgs": sum(len(r[f"missed_by_usgs_{key}"]) for r in ok),
            "false_in_usgs": sum(r[f"false_in_usgs_{key}"] for r in ok),
            "verdict_differs": sum(r[f"verdict_differs_{key}"] for r in ok),
        }
    return {"rows": rows, "summary": summary}


# --- C: agents ---

async def _agent_trip(trip: dict, answers: dict, notes: str = "", bike_share: bool = False) -> dict:
    import app
    from agents import SQLiteSession
    from route_agents import critic, planner, profile_reader

    tally = planner.TOKENS.set({})  # counts every model call below, by agent
    profile = rider_profile.from_survey(rider_profile.SurveyAnswers(use_bike_share=bike_share, **answers))
    if notes:  # the notes go through the profile reader first, as in the app's survey
        profile = rider_profile.apply_tweaks(profile, await profile_reader.read_notes(notes))
    hooks = app.RecordToolCalls()
    session = SQLiteSession(str(uuid.uuid4()), ":memory:")
    message = f"Plan a bike route from {trip['origin']['name']} to {trip['destination']['name']}."
    token = tools.PROFILE.set(profile)
    start = time.monotonic()
    try:
        reply, verdicts = await critic.plan_with_review(app.agent, message, session, hooks, profile)
    except Exception as e:
        return {"trip": trip["id"], "error": f"{type(e).__name__}: {str(e)[:200]}"}
    finally:
        tools.PROFILE.reset(token)
        tokens = planner.TOKENS.get()
        planner.TOKENS.reset(tally)
    seconds = round(time.monotonic() - start)
    final = verdicts[-1] if verdicts else None
    record = tools.ROUTES.get(final.route_id) if final and final.route_id else None
    lanes = bike_lanes.load()
    meets = score_analysis(record["analysis"], profile.max_uphill_pct, lanes)["meets_limit"] if record else None
    return {
        "trip": trip["id"], "seconds": seconds, "rounds": len(verdicts),
        "sent_back": any(not v.accept for v in verdicts[:-1]) or (bool(verdicts) and not verdicts[0].accept),
        "accepted": bool(final and final.accept),
        "must_fix_first_round": sum(i.severity == "must_fix" for i in verdicts[0].issues) if verdicts else None,
        "reply_issues_last_round": sum(i.kind == "reply" for i in final.issues) if final else None,
        "unavoidable_disclosed": bool(final and any("Unavoidable" in i.detail for i in final.issues)),
        "final_route_meets_limit": meets,
        "tool_calls": len(hooks.tool_calls), "reply_words": len(reply.split()),
        "tokens": tokens,
        **{k: sum(t[k] for t in tokens.values()) for k in ("calls", "input", "cached_input", "output", "thinking")},
    }


def part_c(trips: list[dict]) -> dict:
    chosen = [t for t in trips if t["id"] in AGENT_TRIPS]
    answers = RIDERS["new rider"]
    rows = []
    for t in chosen:  # one at a time: each run already makes parallel model calls
        print(f"  agents: {t['id']}", flush=True)
        rows.append(asyncio.run(_agent_trip(t, answers)))
    # Grader task 1: notes read by the profile reader, a coffee stop, Citi Bike.
    print("  agents: grader task 1", flush=True)
    rows.append({**asyncio.run(_agent_trip(TASK_1, TASK_1["answers"], TASK_1["notes"], bike_share=True)),
                 "trip": "task 1"})
    ok = [r for r in rows if "error" not in r]
    summary = {
        "trips": len(rows), "errors": len(rows) - len(ok), "rider": "new rider",
        "accepted": sum(r["accepted"] for r in ok), "sent_back": sum(r["sent_back"] for r in ok),
        "mean_rounds": statistics.mean(r["rounds"] for r in ok) if ok else None,
        "mean_seconds": statistics.mean(r["seconds"] for r in ok) if ok else None,
        "max_seconds": max((r["seconds"] for r in ok), default=None),
        "final_meets_limit": sum(bool(r["final_route_meets_limit"]) for r in ok),
        "unavoidable_disclosed": sum(r["unavoidable_disclosed"] for r in ok),
        "tokens": _token_summary(ok),
    }
    return {"rows": rows, "summary": summary}


TASK_1 = {"id": "task 1", "origin": {"name": "Columbus Circle"}, "destination": {"name": "Chelsea Piers"},
          "answers": {"elevation": 3, "speed": 2, "scenery": 5},
          "notes": "My knee is a bit sore today, and I want to grab a coffee on the way."}


def _token_summary(rows: list[dict]) -> dict:
    """Mean and max tokens per task, overall and by agent."""
    keys = ("calls", "input", "cached_input", "output", "thinking")
    agents = sorted({a for r in rows for a in r.get("tokens", {})})
    return {
        "mean": {k: _mean(r.get(k) for r in rows) for k in keys},
        "max": {k: max((r.get(k) or 0 for r in rows), default=None) for k in keys},
        "by_agent": {a: {k: _mean((r.get("tokens", {}).get(a) or {}).get(k, 0) for r in rows) for k in keys}
                     for a in agents},
    }


# --- report ---

def _fmt(v, pct=False):
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.0%}" if pct else f"{v:.2f}" if abs(v) < 10 else f"{v:.1f}"
    return str(v)


def _table(headers: list[str], rows: list[list]) -> tuple[str, str]:
    md = "| " + " | ".join(headers) + " |\n|" + "---|" * len(headers) + "\n"
    md += "".join("| " + " | ".join(str(c) for c in r) + " |\n" for r in rows)
    html = "<table><tr>" + "".join(f"<th>{escape(h)}</th>" for h in headers) + "</tr>"
    html += "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
    return md, html


def report(results: dict) -> tuple[str, str]:
    md, html = [], []

    def add(title, text=None, table=None):
        md.append(f"\n## {title}\n" if title.startswith("Part") else f"\n### {title}\n")
        html.append(f"<h2>{escape(title)}</h2>" if title.startswith("Part") else f"<h3>{escape(title)}</h3>")
        if text:
            md.append(text + "\n")
            html.append(f"<p>{escape(text)}</p>")
        if table:
            m, h = _table(*table)
            md.append(m)
            html.append(h)

    meta = results["meta"]
    head = (f"{meta['trips']} trips across the five boroughs, run {meta['run_at']}. Every route is scored by "
            "the same code (USGS 10 m elevation with LiDAR bridge decks, NYC DOT lanes, NYC Parks trees and parks).")
    if "A" in results:
        add("Part A: this app vs plain routing and Google", head + " Climb limits come from the survey: new rider "
            "(hills 1, speed 2) = 3%, default (all 3s) and scenic explorer (hills 3, speed 1, scenery 5) = 7%. The "
            "scenic explorer is in no hurry, so the app may take a longer route through a park or along a greenway "
            "(a green detour). A long climb stays over the limit for 100 m or more; "
            "shorter steep pitches do not fail a route.")
        rows = [[s["rider"], s["system"], s["trips"], _fmt(s.get("meets_limit"), True),
                 _fmt(s.get("long_climbs_over_limit")), _fmt(s.get("steepest_climb_pct")), _fmt(s.get("climb_m")),
                 _fmt(s.get("protected_share"), True), _fmt(s.get("no_lane_share"), True),
                 _fmt(s.get("scenery_index")), _fmt(s.get("park_or_greenway"), True),
                 _fmt(s.get("green_detours")), _fmt(s.get("overlap_google"), True), _fmt(s.get("miles"))]
                for s in results["A"]["summary"]]
        add("Averages over trips", table=(["Rider", "Route from", "Trips", "Meets climb limit", "Long climbs (total)",
                                            "Steepest climb %", "Climbing m", "Protected lane", "No lane",
                                            "Scenery 0-1", "Beside park or on greenway", "Green detours", "On Google's route",
                                            "Miles"],
                                           rows))
        rows = [[r["trip"], r["rider"], r["system"], _fmt(r.get("meets_limit")), _fmt(r.get("steepest_climb_pct")),
                 _fmt(r.get("protected_share"), True), _fmt(r.get("scenery_index")), _fmt(r.get("miles")),
                 r.get("green_detour") or "", r.get("error", "")]
                for r in results["A"]["rows"]]
        add("Per trip", table=(["Trip", "Rider", "Route from", "Meets limit", "Steepest %", "Protected",
                                "Scenery", "Miles", "Detour through", "Error"], rows))
    if "B" in results:
        add("Part B: does each survey slider change the route the way it promises?",
            "One slider at a time from 1 to 5, the other two at 3, own bike. A promise holds on a trip when the "
            "route at 5 is not better than the route at 1 on that measure: hills 5 may climb more, speed 5 is "
            "not longer, scenery 5 is not less green.")
        rows = []
        for s in results["B"]["summary"]:
            for metric, c in s["promises"].items():
                rows.append([s["slider"], f"{s['route_changed']} of {s['route_changed'] + s['route_same']}",
                             metric, f"{c['held']} held, {c['broken']} broken"])
        add("Summary", table=(["Slider", "Trips where the route changed", "Promise checked on", "Result"], rows))
        if all("vs_google" in s for s in results["B"]["summary"]):
            add("Strong preferences vs Google",
                "The same sweeps, each route compared with Google's bicycle route for the trip. On Google's route "
                f"is the share of this app's route within {score_overlap_m()} m of Google's. A route counts as different "
                f"when under {round(DIFFERENT_BELOW * 100)}% of it is on Google's; the last column compares the two on "
                "those trips only, on the measures that slider is about.")

            def pair(m, a, b):
                pct = m.endswith("share")
                return f"{m} {_fmt(a, pct)} vs {_fmt(b, pct)}"

            rows = []
            for s in results["B"]["summary"]:
                for g in s["vs_google"]:
                    cmp = "; ".join(pair(m, c["this app"], c["Google"]) for m, c in g["on_different"].items()) \
                        if g["different"] else "-"
                    rows.append([s["slider"], g["value"], _fmt(g["overlap_google"], True),
                                 f"{g['different']} of {g['trips']}", cmp])
            add("Overlap and differences", table=(["Slider", "Value", "On Google's route (mean)",
                                                    "Trips mostly different", "On those trips: this app vs Google"], rows))
            rows = []
            for s in results["B"]["summary"]:
                for g in s["vs_google"]:
                    if g["value"] == 3:
                        continue
                    for e in g["examples"]:
                        rows.append([s["slider"], g["value"], e["trip"], _fmt(e["overlap_google"], True), e["route"][:60],
                                     "; ".join(pair(m, *e[m]) for m in SLIDER_METRICS[s["slider"]])])
            add("Most different trips at each extreme", table=(["Slider", "Value", "Trip", "On Google's route",
                                                                 "This app's route", "This app vs Google"], rows))
        for s in results["B"]["summary"]:
            metrics = ["steepest_climb_pct", "climb_m", "miles", "minutes", "protected_share", "scenery_index", "park_share",
                       "overlap_google"] + \
                (["meets_limit"] if s["slider"] == "elevation" else [])
            rows = [[v] + [_fmt(s["means"][str(v)].get(m), m in ("protected_share", "park_share", "meets_limit", "overlap_google")) for m in metrics]
                    for v in range(1, 6)]  # keys are strings after the JSON round trip
            add(f"{s['slider']} slider: averages at each value", table=(["Value"] + metrics, rows))
    if "C" in results:
        s = results["C"]["summary"]
        add("Part C: planner and critic agents",
            f"{s['trips']} tasks: five trips with the new-rider survey (3% climb limit), own bike, through the live "
            f"planner/critic loop on Gemini, plus grader task 1 (notes, a coffee stop, Citi Bike). Accepted {s['accepted']} of {s['trips'] - s['errors']}; sent back at least "
            f"once on {s['sent_back']}; mean {_fmt(s['mean_rounds'])} rounds and {_fmt(s['mean_seconds'])} s "
            f"(max {s['max_seconds']} s); final route meets the limit on {s['final_meets_limit']}, with unavoidable "
            f"climbs disclosed on {s['unavoidable_disclosed']}.")
        keys = ["trip", "seconds", "rounds", "sent_back", "accepted", "must_fix_first_round",
                "reply_issues_last_round", "unavoidable_disclosed", "final_route_meets_limit", "tool_calls", "error"]
        add("Per trip", table=(keys, [[_fmt(r.get(k)) for k in keys] for r in results["C"]["rows"]]))
        t = s.get("tokens")
        if t:
            add("Tokens per task",
                "Model tokens per task (one rider message, planner and critic rounds included; task 1 also reads the "
                "survey notes), counted from the Agents SDK's usage on each run. Thinking tokens are part of output "
                "(Google bills them as output). Cached input is part of input. A round cut off by the time budget "
                "isn't counted, so these are lower bounds when that happens. Cost = input x input price + output x "
                "output price, at the model's Vertex AI rates.")
            cols = ["calls", "input", "cached_input", "output", "thinking"]
            rows = [["mean per task"] + [_fmt(t["mean"][k]) for k in cols],
                    ["max per task"] + [_fmt(t["max"][k]) for k in cols]]
            rows += [[f"{a} (mean)"] + [_fmt(v[k]) for k in cols] for a, v in t["by_agent"].items()]
            add("Tokens", table=([""] + cols, rows))
            rows = [[r["trip"], r.get("rounds"), r.get("calls"), r.get("input"), r.get("output"), r.get("thinking")]
                    for r in results["C"]["rows"] if "error" not in r]
            add("Tokens by trip", table=(["Trip", "Rounds", "Model calls", "Input", "Output", "Thinking"], rows))
    if "D" in results:
        add("Part D: bridge elevation, 10 m model vs LiDAR",
            "Every trip whose route (default survey, own bike) crosses a bridge, scored three ways: the 10 m "
            "bare-earth model alone (it follows the water or ground under a bridge), a straight ramp across each "
            "bridge (what a city without LiDAR gets), and LiDAR deck heights (what the app uses). The route is the "
            "same in all three, so differences come from the bridges alone. LiDAR is used for bridge decks only, "
            "so hills on streets can't be compared this way. Possible artifacts are climbs the app flags as likely "
            "elevation errors rather than real hills.")
        rows = [[s["source"], s["trips"], _fmt(s["steepest_climb_pct"]), _fmt(s["climb_m"]),
                 s["possible_artifacts"], f"{s['meets_limit']} of {s['trips']}"] for s in results["D"]["summary"]]
        add("Averages over trips with a bridge", table=(["Elevation source", "Trips", "Steepest climb %",
                                                          "Climbing m", "Possible artifacts", "Meets 7% limit"], rows))
        rows = [[r["trip"], r["bridges"][:50], _fmt(r["lidar_coverage"], True), r["source"],
                 _fmt(r["steepest_climb_pct"]), _fmt(r["climb_m"]), r["possible_artifacts"]]
                for r in results["D"]["rows"]]
        add("Per trip", table=(["Trip", "Bridges", "LiDAR coverage", "Elevation source", "Steepest %",
                                "Climbing m", "Possible artifacts"], rows))
    if "E" in results and "error" not in results["E"]:
        e = results["E"]
        add("Part E: lane data, NYC DOT vs OpenStreetMap",
            f"Every route from part A for the default rider (this app, plain routing, Google; {e['km']} km in all), "
            "with its lane at each point read from NYC DOT's bike map and from OpenStreetMap's cycleway tags "
            "(scripts/prep_osm_lanes.py), matched by the same direction-aware code. OSM is what another city would "
            f"have. The two agree on the lane type for {_fmt(e['agree'], True)} of the distance. Protected: DOT "
            f"{_fmt(e['protected_dot'], True)}, OSM {_fmt(e['protected_osm'], True)}. No lane: DOT "
            f"{_fmt(e['no_lane_dot'], True)}, OSM {_fmt(e['no_lane_osm'], True)}.")
        tiers = ["protected", "painted", "shared", "unpaved", "none"]
        rows = [[f"DOT: {d}"] + [_fmt(e["matrix"][d][o], True) for o in tiers] for d in tiers]
        add("Share of all distance, by DOT's lane type (rows) and OSM's (columns)",
            table=(["", *[f"OSM: {o}" for o in tiers]], rows))
        rows = [[r["trip"], r["system"], _fmt(r["km"]), _fmt(r["agree"], True), _fmt(r["protected_dot"], True),
                 _fmt(r["protected_osm"], True), _fmt(r["no_lane_dot"], True), _fmt(r["no_lane_osm"], True)]
                for r in e["rows"]]
        add("Per route", table=(["Trip", "Route from", "km", "Same lane type", "Protected (DOT)", "Protected (OSM)",
                                 "No lane (DOT)", "No lane (OSM)"], rows))
    if "F" in results:
        s = results["F"]["summary"]
        add("Part F: street elevation, USGS 10 m vs 1 m LiDAR",
            f"This app's route (default survey) and Google's for every trip ({s['routes'] - s['errors']} routes, "
            f"{s['km']} km), graded with the USGS 10 m model the app uses and with the 2017 NYC LiDAR bare-earth "
            "DEM averaged to 1 m (streamed from NOAA's copy along each route; the survey Project 1 used). Bridges get "
            "the same LiDAR deck heights in both, so differences come from streets. A climb counts when it is over "
            "the limit sustained over 100 m (the rule that fails a route). Missed: LiDAR finds it and 10 m has nothing within 50 m. Invented: the "
            f"reverse. Mean elevation difference {_fmt(s['mean_abs_diff_m'])} m.")
        rows = [["USGS 10 m", _fmt(s["steepest_usgs"]), _fmt(s["climb_m_usgs"])],
                ["LiDAR 1 m", _fmt(s["steepest_lidar"]), _fmt(s["climb_m_lidar"])]]
        add("Averages per route", table=(["Elevation", "Steepest climb %", "Climbing m"], rows))
        rows = [[f"{k}%", v["climbs_lidar"], v["climbs_usgs"], v["missed_by_usgs"], v["false_in_usgs"],
                 v["verdict_differs"]] for k, v in s["by_limit"].items()]
        add("Climbs sustained over the limit, at each survey limit", table=(
            ["Limit", "Found by LiDAR", "Found by 10 m", "Missed by 10 m", "Invented by 10 m",
             "Routes where pass/fail differs"], rows))
        missed = [[r["trip"], r["system"], k, "; ".join(r[f"missed_by_usgs_{k}"])]
                  for r in results["F"]["rows"] if "error" not in r for k in ("3", "5", "7") if r[f"missed_by_usgs_{k}"]]
        if missed:
            add("Climbs 10 m missed", table=(["Trip", "Route from", "Limit %", "Climb (LiDAR grade, where)"], missed))
        rows = [[r["trip"], r["system"], _fmt(r.get("km")), _fmt(r.get("mean_abs_diff_m")), _fmt(r.get("max_abs_diff_m")),
                 _fmt(r.get("steepest_usgs")), _fmt(r.get("steepest_lidar")), _fmt(r.get("climb_m_usgs")),
                 _fmt(r.get("climb_m_lidar")), r.get("error", "")] for r in results["F"]["rows"]]
        add("Per route", table=(["Trip", "Route from", "km", "Mean diff m", "Max diff m", "Steepest 10 m",
                                 "Steepest LiDAR", "Climbing 10 m", "Climbing LiDAR", "Error"], rows))
    title = "NYC Bike Router: eval results"
    md_text = f"# {title}\n" + "".join(md)
    html_text = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title><style>"
                 "body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#222}"
                 "table{border-collapse:collapse;margin:.5rem 0 1.5rem;font-size:.85rem}"
                 "th,td{border:1px solid #ddd;padding:.3rem .5rem;text-align:left}th{background:#f4f4f4}"
                 f"</style></head><body><h1>{title}</h1>" + "".join(html) + "</body></html>")
    return md_text, html_text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="A,B,C,D,E,F")
    ap.add_argument("--trips", default="")
    args = ap.parse_args()
    parts = {p.strip().upper() for p in args.parts.split(",")}
    trips = load_trips([t for t in args.trips.split(",") if t])
    lanes = bike_lanes.load()
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}  # keep parts not rerun
    results["meta"] = {"trips": len(trips), "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    for part, fn in (("A", lambda: part_a(trips, lanes)), ("B", lambda: part_b(trips, lanes)),
                     ("C", lambda: part_c(trips)), ("D", lambda: part_d(trips, lanes)),
                     ("E", lambda: part_e(trips, lanes)), ("F", lambda: part_f(trips, lanes))):
        if part in parts:
            start = time.monotonic()
            print(f"Part {part}...", flush=True)
            results[part] = fn()
            print(f"  done in {time.monotonic() - start:.0f} s", flush=True)
    path.write_text(json.dumps(results, indent=1, default=str))
    md, html = report(json.loads(path.read_text()))
    (RESULTS / "report.md").write_text(md, encoding="utf-8")
    (RESULTS / "report.html").write_text(html, encoding="utf-8")
    print(f"Wrote {RESULTS / 'report.md'}")


if __name__ == "__main__":
    main()
