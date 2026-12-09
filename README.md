# NYC Bike Router

A bike route planner for new Citi Bike riders, all five boroughs. The rider answers a short survey, a planner agent proposes routes, a critic agent checks them against the rider's limits and sends weak ones back, and the rider approves a route before downloading it as GPX.

**Live app:** https://nyc-bike-router-git-2kjr74cbla-ue.a.run.app (Columbia Google sign-in)

## Class concepts

| Concept | Group | Where | See it in |
|---|---|---|---|
| Structured output | Tools and Harnesses | `rider_profile.py` (`ProfileTweaks`), `route_agents/planner.py` (`PlannerAnswer`), `route_agents/critic.py` (`CriticVerdict`) | Task 1 |
| Generator/Critic | Multi-Agent | `route_agents/critic.py` (`plan_with_review`, up to `MAX_ROUNDS` = 3) | Task 2 |
| Human-in-the-loop approval | Tools and Harnesses | `gpx.py`, `app.py` (`POST /routes/{id}/approve`; GPX export returns 403 until approved) | Task 3 |
| Offline eval suite | Evaluation | `evals/` (`run_evals.py`, `score.py`, `baselines.py`, `trips.jsonl`) | `/evals` on the live app |

Tool calling, `RunHooks` and `SQLiteSession` came from Project 1 and aren't counted.

## Grader tasks

Start each from the live app. Replies take 30 to 90 s; the side panel shows each tool call and critic verdict as it happens.

**Task 1: notes change the profile.** Let's Ride → From `Columbus Circle`, To `Chelsea Piers` → Citi Bike → hills 3 → speed 2 → scenery 5 → notes: `My knee is a bit sore today, and I want to grab a coffee on the way.` → Plan my ride.

- The tags show **climbs ≤ 3%** (hills 3 alone gives 5%) and **stop: coffee**, with a sentence explaining why.
- A route of about 3 miles on protected lanes and the Hudson River Greenway. On the map: a labeled pin at a café on the way, an **X** at the dock where the ride ends, two smaller backup docks, the walk, and a flag at Chelsea Piers. Under the reply, the route critic's verdict.

**Task 2: the critic sends a route back.** Let's Ride → From `Apollo Theater`, To `Columbia University` → My own bike → hills 1 → leave the rest → Plan my ride.

- A critic row marked ↩ **sent back: 1 to fix**: a climb on La Salle Street that stays over the 3% limit for 100 m (short steeper pitches are only mentioned).
- The planner re-plans, then a second critic row marked ✓ **accepted**, with that climb now labeled **unavoidable** (Columbia is on a ridge). Under the reply: **accepted after 1 revision**.

**Task 3: export needs approval.** On the route from Task 2:

1. Under the route, **Take this route with you** lists its warnings, and **Download GPX** is greyed out.
2. Open `<live app>/routes/<route id>/gpx` in a new tab, using the id shown in the critic row: **403, not approved**.
3. Click **Approve route**: Download GPX unlocks. The file has the ride with elevations, a waypoint per turn, and the approval time and warnings in its description.

## Limits

- The 2017 LiDAR has no points over the middle of the long river spans; heights there are interpolated between the measured ends. Bridges under 300 m use a straight ramp, labeled "estimated".
- Some short place names geocode badly (plain "Union Square"). Add a borough or cross street.

## Data

Stadia Maps (Valhalla, Pelias), NYC Geoclient, NYC DOT bike routes, USGS 3DEP 10 m, NYC LION bridges, 2017 NYC LiDAR (class 17 bridge deck, via NOAA), NYC Parks trees and park properties, Citi Bike GBFS (live).

## Running it

Local: put `STADIA_API_KEY` and `NYC_GEOCLIENT_KEY` in `.env`, run `gcloud auth application-default login`, `uv run scripts/prep_data.py`, then `uv run app.py` (http://localhost:8000). Tests: `uv run pytest`.

Deploy: `bash scripts/setup_gcp.sh` uploads `data/` and the keys, then Cloud Run deploys from GitHub with the bucket mounted at `/data` (`DATA_DIR=/data`), 2 GiB memory and max 1 instance (routes live in memory).

## What's new since Project 1

Project 1, [rollerblade-router](https://github.com/claire-gallagher/rollerblade-router), was a single tool-calling agent that planned skate routes in Manhattan.

| New in this project | Reused from Project 1 |
|---|---|
| **Critic agent** that checks every answer and sends it back to the planner (`route_agents/critic.py`) | Stadia routing and geocoding (`stadia.py`), NYC Geoclient (`geoclient.py`), place lookup (`places.py`) |
| **Survey → structured rider profile**, with free-text notes read by a model (`rider_profile.py`, `route_agents/profile_reader.py`) | Grade math (`grade.py`) and the raster sampler (`elevation.py`) |
| **Rider approval before GPX export** (`gpx.py`, approve endpoint) | DOT bike lane matching (`bike_lanes.py`), extended to five boroughs |
| **Citi Bike end-dock planning** from the live feed, plus the walk from the dock (`citibike.py`) | FastAPI shell, streaming, tool calling, `RunHooks`, `SQLiteSession` (`app.py`) |
| **Scenery score** from 900k street trees, parks and greenways (`scenery.py`) | |
| **Bridge grades from LiDAR deck points**, filtering out towers and upper decks (`bridges.py`) | |
| **Citywide elevation** (USGS 10 m) and a **map-first survey UI** (`index.html`) | |

## Acknowledgements

Inspired by [BikeButler](https://makeabilitylab.cs.washington.edu/project/bikebutler/) (UW Makeability Lab). Built on my Project 1, with help from Claude Code.
