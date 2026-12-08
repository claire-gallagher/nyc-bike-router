# Evals

`uv run evals/run_evals.py [--parts A,B,C] [--trips t01,t02]` writes `results/report.md` and `results/report.html`, which the app serves at `/evals`.

- **A. Baselines:** 15 fixed trips (`trips.jsonl`), this app's route for two riders against plain bike routing and Google's bicycle route.
- **B. Survey sweeps:** each slider from 1 to 5 with the other two at 3. Does the route change, and in the direction the slider promises?
- **C. Agents:** 5 trips through the live planner and critic: rounds, send-backs, time, and whether the final route meets the limit.

Every route is scored by `score.py`, using the same elevation, lane, bridge and scenery code the app uses. A and B call no model. C calls Gemini. Google needs `GOOGLE_MAPS_API_KEY`; its responses are cached in `cache/` (gitignored) and only the metrics are committed. Apple Maps has no public cycling-route API.
