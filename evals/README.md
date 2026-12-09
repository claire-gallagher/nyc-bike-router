# Evals

`uv run evals/run_evals.py [--parts A,B,C,D,E,F] [--trips t01,t02]` writes `results/report.md` and `results/report.html`, which the app serves at `/evals`.

- **A. Baselines:** 15 fixed trips (`trips.jsonl`), this app's route for two riders against plain bike routing and Google's bicycle route.
- **B. Survey sweeps:** each slider from 1 to 5 with the other two at 3. Does the route change, and in the direction the slider promises?
- **C. Agents:** 5 trips through the live planner and critic: rounds, send-backs, time, and whether the final route meets the limit.
- **D. Bridge elevation:** every route that crosses a bridge, scored with the 10 m model alone, a straight ramp across bridges, and LiDAR deck heights.

A and B also measure segment overlap with Google's route: the share of this app's route within 20 m of Google's (`score.overlap`). B's "Strong preferences vs Google" table compares the routes at each end of every slider with Google's. - **F. Street elevation:** this app's and Google's routes graded with USGS 10 m (what the app uses) and with the 2017 NYC LiDAR DEM at 1 m, streamed from NOAA along each route (the survey Project 1 used): climbs the 10 m model misses or invents at each survey limit.
- **E. Lane data:** the same routes' lanes read from NYC DOT's map and from OpenStreetMap (`scripts/prep_osm_lanes.py`), matched by the same code: how often they agree, and where they differ. The app itself uses DOT only.

Every route is scored by `score.py`, using the same elevation, lane, bridge and scenery code the app uses. A and B call no model. C calls Gemini. Google needs `GOOGLE_MAPS_API_KEY`; its responses are cached in `cache/` (gitignored) and only the metrics are committed. Apple Maps has no public cycling-route API.
