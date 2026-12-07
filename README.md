# NYC Bike Router

Capstone project: a bike route planner for new riders in all five boroughs of New York City. The rider answers a short survey, a planner agent proposes routes, a critic agent checks them against the rider's profile, and the rider approves a route before downloading it as a GPX file for their navigation app.

> **Status:** skeleton. Routing, geocoding, grade analysis, DOT lane matching, the map UI, and the Cloud Run setup come from Project 1 and run today. Everything marked **stub** below is planned and not built yet.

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

## Planned features

| Feature | Where | Status |
|---|---|---|
| USGS 3DEP 10 m elevation for all five boroughs | `elevation.py`, `scripts/prep_elevation.py` | works |
| Bridge decks (bare-earth models drop bridges) | `bridges.py`, `scripts/prep_bridges.py`, `scripts/prep_bridge_decks.py` | works with straight ramps: LION finds the bridges and each is rebuilt as a straight ramp between its ends, labeled "estimated" in the route. LiDAR deck heights (which keep the hump) are coded and tested but the citywide deck file isn't built yet, so they're off for now |
| NYC DOT lanes with OpenStreetMap fallback | `bike_lanes.py`, `osm_lanes.py` | DOT works; OSM stub |
| Citi Bike end-dock planning (live GBFS) | `citibike.py`, `tools.plan_bike_route(use_bike_share=True)`, `stadia.compute_walk` | works: the ride starts where the rider is (they find a bike in the Citi Bike app) and ends at the nearest dock within 500 m of the destination with at least 3 open slots, plus backups and a walking leg from Stadia; no dock in reach (e.g. Staten Island) returns an error telling the agent to plan for the rider's own bike |
| Survey to structured rider profile | `rider_profile.py`, `route_agents/profile_reader.py`, `POST /profile`, `index.html` | works: a map-first survey (one question per card) turns 1-5 scores into a `RiderProfile` in code; free-text notes go to a model that must return `ProfileTweaks` (structured output), merged under code rules (notes can only make the climb limit stricter) |
| Planner and critic agents | `route_agents/planner.py`, `route_agents/critic.py` | works: the planner answers with a `PlannerAnswer` (the route it recommends and its reply). Code checks that route against the profile (climbs too long to walk, missing end dock, missing stops), and a critic model returns a structured verdict on the reply (wrong numbers, unsupported claims, omissions). The planner revises up to `MAX_ROUNDS` = 3 rounds within a 150 s budget; climbs that survive a re-plan are accepted as unavoidable and disclosed. Each verdict shows in the chat's tool panel, with a badge under the reply |
| Rider approval before GPX export | `gpx.py`, `POST /routes/{id}/approve`, `GET /routes/{id}/gpx`, `index.html` | works: under each route the rider sees its warnings (climbs too long to walk, estimated bridge grades, missing elevation data, dock counts) and approves it; only then does Download GPX unlock, and the server refuses export (403) until then. The GPX 1.1 file has the ride as a track with elevations, the walk from the Citi Bike dock as a second track, waypoints for start, stops, dock, destination and every turn, and the approval time and warnings in its description |
| Scenery metric (street trees, parks, greenways) | `scenery.py`, `scripts/prep_scenery.py`, `bike_lanes.greenway_at` | works: every route reports living trees within 15 m per 100 m, the share of the ride beside a park or on a DOT greenway, and which ones, plus a 0-1 index combining them. Riders with scenery score 4-5 get greener routes ranked higher (never above the climb limit), and the critic sends back a pick when a route planned alongside is clearly greener and just as safe. NYC data only; missing layers are reported, not estimated |
| Offline eval set | `evals/` | stub |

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
2. When creating the service, set:
   - **Entrypoint:** `uvicorn app:app --host 0.0.0.0 --port $PORT`
   - **Volume:** the Cloud Storage bucket, read-only, mounted at `/data`, plus the env var `DATA_DIR=/data`
   - **Secrets as env vars:** `STADIA_API_KEY` and `NYC_GEOCLIENT_KEY`
   - **Max instances 1**, because planned routes live in memory

## Acknowledgements

Inspired by [BikeButler](https://makeabilitylab.cs.washington.edu/project/bikebutler/) (UW Makeability Lab). Code in this skeleton was adapted from Project 1 with help from Claude Code.
