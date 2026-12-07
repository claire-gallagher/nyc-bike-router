# NYC Bike Router

Capstone project: a bike route planner for new riders in all five boroughs of New York City. The rider answers a short survey, a planner agent proposes routes, a critic agent checks them against the rider's profile, and the rider approves a route before downloading it as a GPX file for their navigation app.

**Deployed app:** https://nyc-bike-router-git-2kjr74cbla-ue.a.run.app (sign in with a Columbia Google account)

The trip it plans: find a bike near the start in the Citi Bike app (or bring your own), ride the route that best fits your survey, dock near the destination where there are open slots, then walk the rest. Staten Island has no Citi Bike, so routes there are own-bike only.

## Grader tasks

Each task starts from the deployed app's home page and takes under 5 minutes. A reply usually arrives in 30 to 90 seconds: the page shows a running timer and each tool call and critic verdict as it happens. Model wording varies from run to run; the numbers come from code and data, so they should match closely.

### Task 1: survey notes become a structured profile, and the route follows it

1. Click **Let's Ride**.
2. **Where are you riding?** From `Columbus Circle`, To `Chelsea Piers`. Click **Next**.
3. **What are you riding?** Leave **Citi Bike** selected. **Next**.
4. **How hilly can it be?** Leave it at 3. **Next**.
5. **How much does getting there fast matter?** Set 2. **Next**.
6. **Do you want a scenic ride?** Set 5. **Next**.
7. **Anything else about today's ride?** Type `My knee is a bit sore today, and I want to grab a coffee on the way.` Click **Plan my ride**.

What you should see:

- The tags at the top of the panel show **climbs ≤ 3%** (hills 3 alone gives 5%: the notes made it stricter) and **stop: coffee**, with one sentence explaining the change. This is the model's `ProfileTweaks` structured output, merged into the profile by code.
- The tool panel lists `find_place` calls for the stop, then `plan_bike_route` and `get_grade_details`, then a **critic** row: round 1, accepted.
- A reply recommending a route of about 3 miles, mostly on protected lanes and the Hudson River Greenway, with a coffee stop around 9th Avenue, an end dock near Pier 61 with its open-slot count, and the walk from the dock. Under it: **Checked by the route critic: accepted first time**.
- On the map: the route colored by bike facility, the stop, the dock, and the dotted walking leg. Each route chip shows a green line (trees per 100 m, % beside a park, % greenway).

### Task 2: the critic sends a route back, and the planner revises it

1. Click **Let's Ride**.
2. From `Apollo Theater`, To `Columbia University`. **Next**.
3. Choose **My own bike**. **Next**.
4. **How hilly can it be?** Set 1 (flat). **Next**.
5. Leave speed and scenery at 3, leave the notes empty, and click **Plan my ride**.

What you should see:

- The tool panel shows the planner's first try, then a **critic** row marked ↩ **sent back: 1 to fix**, with a **Fix:** line like `La Salle Street between Amsterdam Avenue and Claremont Avenue: 6.0% climb over 100 m: too long to walk, over the 3% limit`.
- The planner re-plans (more `plan_bike_route` / `get_grade_details` calls), then a second critic row marked ✓ **accepted**. The La Salle climb is now listed as a mention: **Unavoidable after re-planning**. Columbia sits on the Morningside Heights ridge, so every route climbs.
- The reply names that climb and the short walkable ones, and under it: **Checked by the route critic: accepted after 1 revision**.

### Task 3: export needs the rider's approval

Continue on the page from Task 2 (any planned route works).

1. Below the cue sheet of the selected route, find **Take this route with you**. It lists the warnings, here **1 climb(s) steeper than your 3% limit and too long to walk easily.**, and the **Download GPX** button is greyed out.
2. Take the route id from the critic row (`route xxxxxxxx`) and open `<deployed URL>/routes/xxxxxxxx/gpx` in a new tab. The server answers **403** with `Route xxxxxxxx has not been approved...`.
3. Back on the page, click **Approve route**. The button changes to **Approved**, a status line shows the time, and **Download GPX** turns active.
4. Click **Download GPX** (or reload the tab from step 2). You get `route-xxxxxxxx.gpx`. Opened in a text editor, it has:
   - `<metadata><desc>` with "approved by the rider at <time>" and the same warning;
   - waypoints named `Start`, `Destination` and one per turn;
   - a `<trk>` of type `cycling` whose points carry `<ele>`.

   A Citi Bike route (Task 1) also has a `Dock here` waypoint and a second `<trk>` of type `walking`.

## Class concepts

| Concept | Group | Where it lives | Where to see it |
|---|---|---|---|
| Structured output | Tools and Harnesses | `rider_profile.py` (`ProfileTweaks`, `RiderProfile`, `apply_tweaks`), `route_agents/profile_reader.py`; `route_agents/planner.py` (`PlannerAnswer`); `route_agents/critic.py` (`CriticVerdict`, `Issue`, `ModelReview`) | Task 1 (profile tags from the notes); Tasks 1-2 (critic rows list typed issues); `POST /profile` and `/chat` return them as JSON |
| Generator/Critic | Multi-Agent | `route_agents/critic.py` (`plan_with_review`, `check_route`, `judge`, `MAX_ROUNDS` = 3) with the planner in `route_agents/planner.py` | Task 2 |
| Human-in-the-loop approval | Tools and Harnesses | `gpx.py` (`warnings`, `approve`, `to_gpx` raising `NotApproved`); `app.py` (`POST /routes/{id}/approve`, `GET /routes/{id}/gpx` returns 403 until approved); `index.html` (`renderApproval`) | Task 3 |

How they fit together: the profile reader turns free-text notes into a `ProfileTweaks` object, and code merges it into the `RiderProfile`; notes can only make the climb limit stricter. The planner (generator) calls tools and must answer with a `PlannerAnswer`. The critic combines code checks against the profile (climbs too long to walk, missing end dock, missing stops, a clearly greener route planned alongside) with a critic model that reviews the reply against the computed facts. The model's `ModelReview` can add issues but can't overrule a code check. A `CriticVerdict` that isn't accepted goes back to the planner, at most `MAX_ROUNDS` = 3 rounds within a 150 s budget. Climbs that survive a re-plan are accepted as unavoidable and disclosed. GPX export is plain serialization written by code from the stored route, not model output.

Carried over from Project 1 and **not** counted here: tool calling (`tools.py`), `RunHooks` (`app.RecordToolCalls`, now also streaming critic verdicts) and `SQLiteSession` (chat history).

## Built on Project 1

This repo starts from my Project 1, [rollerblade-router](https://github.com/claire-gallagher/rollerblade-router) (Skate Router), a grade-aware rollerblading route agent for Manhattan. Carried over and adapted from skates to bikes and from Manhattan to the whole city:

| Part | Files | Changes from Project 1 |
|---|---|---|
| Stadia Maps routing (Valhalla) and geocoding (Pelias) | `stadia.py` | Bike speed and costing knobs exposed for the rider profile; city-wide focus |
| NYC Geoclient v2 | `geoclient.py` | Unchanged |
| Place lookup | `places.py` | Five-borough service area; Central Park skating gazetteer removed |
| Grade math | `grade.py` | Unchanged math; limits are placeholders until the profile sets them |
| Raster sampler | `elevation.py` | Same sampler, pointed at USGS 10 m instead of LiDAR |
| NYC DOT lane matching | `bike_lanes.py`, `scripts/prep_bike_lanes.py` | All five boroughs; OSM fallback hook |
| Agent tools | `tools.py` | `plan_bike_route`; skate-loop catalog removed |
| FastAPI app and streaming | `app.py`, `scripts/chat_cli.py` | Planner agent moved to `route_agents/`; approval and GPX endpoints |
| Leaflet map UI | `index.html` | Rebranded; city-wide view |
| Cloud Run deploy | `scripts/setup_gcp.sh` | New bucket name and data check |

Left out: the skate-specific parts (loop catalog, Central Park drive gazetteer, skating speeds and prompts) and the LiDAR bare-earth prep. LiDAR returns in two places: bridge deck heights from the 2017 point cloud (`scripts/prep_bridge_decks.py`), and as a ground-truth reference for the eval.

## What's built

| Feature | Where | Status |
|---|---|---|
| USGS 3DEP 10 m elevation for all five boroughs | `elevation.py`, `scripts/prep_elevation.py` | works |
| Bridge decks (bare-earth models drop bridges) | `bridges.py`, `scripts/prep_bridges.py`, `scripts/prep_bridge_decks.py` | works: LION finds the bridges; for the 73 bridges of 300 m or more (every river crossing, plus pieces filed under other names that touch them) heights come from class 17 "bridge deck" points in the 2017 LiDAR, so the rise to mid-span is measured (e.g. Brooklyn Bridge 4.4%, Manhattan Bridge 3.5%). Readings from another level (towers, upper decks, the 7 train viaduct, tracks beside the path) are dropped against the local trend. The survey has no points over the middle of the long spans, so that part is a straight line between the measured ends. Shorter overpasses are straight ramps labeled "estimated" |
| NYC DOT lanes with OpenStreetMap fallback | `bike_lanes.py`, `osm_lanes.py` | DOT works; OSM stub |
| Citi Bike end-dock planning (live GBFS) | `citibike.py`, `tools.plan_bike_route(use_bike_share=True)`, `stadia.compute_walk` | works: the ride starts where the rider is (they find a bike in the Citi Bike app) and ends at the nearest dock within 500 m of the destination with at least 3 open slots, plus backups and a walking leg from Stadia; no dock in reach (e.g. Staten Island) returns an error telling the agent to plan for the rider's own bike |
| Survey to structured rider profile | `rider_profile.py`, `route_agents/profile_reader.py`, `POST /profile`, `index.html` | works: a map-first survey (one question per card) turns 1-5 scores into a `RiderProfile` in code; free-text notes go to a model that must return `ProfileTweaks` (structured output), merged under code rules (notes can only make the climb limit stricter) |
| Planner and critic agents | `route_agents/planner.py`, `route_agents/critic.py` | works: the planner answers with a `PlannerAnswer` (the route it recommends and its reply). Code checks that route against the profile (climbs too long to walk, missing end dock, missing stops), and a critic model returns a structured verdict on the reply (wrong numbers, unsupported claims, omissions). The planner revises up to `MAX_ROUNDS` = 3 rounds within a 150 s budget; climbs that survive a re-plan are accepted as unavoidable and disclosed. Each verdict shows in the chat's tool panel, with a badge under the reply |
| Rider approval before GPX export | `gpx.py`, `POST /routes/{id}/approve`, `GET /routes/{id}/gpx`, `index.html` | works: under each route the rider sees its warnings (climbs too long to walk, estimated bridge grades, missing elevation data, dock counts) and approves it; only then does Download GPX unlock, and the server refuses export (403) until then. The GPX 1.1 file has the ride as a track with elevations, the walk from the Citi Bike dock as a second track, waypoints for start, stops, dock, destination and every turn, and the approval time and warnings in its description |
| Scenery metric (street trees, parks, greenways) | `scenery.py`, `scripts/prep_scenery.py`, `bike_lanes.greenway_at` | works: every route reports living trees within 15 m per 100 m, the share of the ride beside a park or on a DOT greenway, and which ones, plus a 0-1 index combining them. Riders with scenery score 4-5 get greener routes ranked higher (never above the climb limit), and the critic sends back a pick when a route planned alongside is clearly greener and just as safe. NYC data only; missing layers are reported, not estimated |
| Offline eval set | `evals/` | not built: the folder holds stubs that raise `NotImplementedError` |

## Known limitations

- **Bare place names.** Stadia's geocoder finds nothing for some short names, such as plain "Union Square". The planner then asks for a borough or a nearby street. Borough and city centroids are never used as trip endpoints.
- **Response time.** Gemini on Vertex AI varies: most answers take 30 to 90 seconds, and revision rounds stop at a 150 s budget.
- **Bridge mid-spans.** The 2017 LiDAR has no points over the middle of the long river spans, so heights there are a straight line between the measured ends, and bridges under 300 m are straight ramps labeled "estimated". Where several levels are in view, the deck kept is the one most readings agree on, which may not be the one the path is on.

## Data sources

| Need | Source |
|---|---|
| Routing | [Stadia Maps](https://stadiamaps.com/) hosted [Valhalla](https://valhalla.github.io/valhalla/api/route/api-reference/), `bicycle` costing on OpenStreetMap |
| Landmarks | Stadia Maps geocoding (Pelias) |
| Addresses, intersections | [NYC Geoclient v2](https://api-portal.nyc.gov/) (NYC Department of City Planning) |
| Bike facilities | NYC DOT, [New York City Bike Routes](https://data.cityofnewyork.us/dataset/New-York-City-Bike-Routes/mzxg-pwib); OSM cycleway tags as fallback (planned) |
| Elevation | [USGS 3DEP](https://www.usgs.gov/3d-elevation-program) 1/3 arc-second DEM |
| Bridge locations | NYC DCP [LION](https://www.nyc.gov/site/planning/data-maps/open-data/dwn-lion.page) street segments whose roadway type is Bridge |
| Bridge deck heights | 2017 NYC Topobathy LiDAR point cloud, class 17 (bridge deck), via [NOAA's copy](https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/entwine/geoid18/9306/ept.json) |
| Street trees | NYC Parks [Forestry Tree Points](https://data.cityofnewyork.us/Environment/Forestry-Tree-Points/hn5i-inap), living trees only |
| Parks | NYC Parks [Parks Properties](https://data.cityofnewyork.us/Recreation/Parks-Properties/enfh-gkve), without buildings, operations yards and lots |
| Greenways | NYC DOT bike route map's greenway system field (`gwsystem`) |
| Bike share | Citi Bike [GBFS](https://gbfs.org/) feed, live (status cached 60 s) |

## Running locally

1. Get two free API keys and put them in `.env` (copy `.env.example`):
   - `STADIA_API_KEY` from [Stadia Maps](https://client.stadiamaps.com/signup/)
   - `NYC_GEOCLIENT_KEY` from the [NYC API Portal](https://api-portal.nyc.gov/): subscribe to *Geoclient v2 User*
2. Sign in for Gemini on Vertex AI: `gcloud auth application-default login`
3. Build `data/`: `uv run scripts/prep_data.py`
4. Check the keys and data: `uv run scripts/smoke.py`
5. Start the app with `uv run app.py`, then open http://localhost:8000

Tests: `uv run pytest`. Terminal chat: `uv run scripts/chat_cli.py "your question"`.

## Deploying

Same setup as Project 1: continuous deployment from GitHub to Cloud Run, with `data/` in a Cloud Storage bucket mounted into the service.

1. `gcloud auth login`, then `bash scripts/setup_gcp.sh`. This uploads `data/` to a bucket, stores the two API keys in Secret Manager, and gives the service's account access to both and to Vertex AI.
2. In Cloud Run, choose **Connect repository**, then Developer Connect and this repo's `main` branch, built with a buildpack. When creating the service, set:
   - **Entrypoint:** `uvicorn app:app --host 0.0.0.0 --port $PORT`
   - **Volume:** the Cloud Storage bucket, read-only, mounted at `/data`, plus the env var `DATA_DIR=/data`
   - **Secrets as env vars:** `STADIA_API_KEY` from `bike-stadia-api-key` and `NYC_GEOCLIENT_KEY` from `bike-nyc-geoclient-key` (latest)
   - **Max instances 1**, because planned routes live in memory
   - **Memory 2 GiB.** The elevation raster, tree index and park shapes take about 550 MB once a route is planned, over the 512 MiB default
   - **Authentication:** require authentication with Identity-Aware Proxy, principal `columbia.edu`
3. In the Stadia Maps dashboard, add the service's `run.app` domain, so the browser can load map tiles from it. Localhost works without this.

## Acknowledgements

Inspired by [BikeButler](https://makeabilitylab.cs.washington.edu/project/bikebutler/) (UW Makeability Lab). Code was adapted from Project 1 and written with help from Claude Code.
