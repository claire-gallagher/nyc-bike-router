# Evals (stub)

Offline checks that run without the UI. Two kinds:

1. **Route cases** (`cases.jsonl`): origin/destination pairs per rider profile, each checked
   deterministically: steepest grade within the profile's limits, protected-lane share, no wrong-way
   travel on one-way lanes, detour ratio. Target is 15 to 25 cases per profile.
2. **Data fallback** (`lidar_reference.py`, `lanes_agreement.py`, TODO): how much is lost using national or
   crowd-sourced data instead of the city's own.
   - Elevation: USGS 10 m vs. Project 1's 1 m NYC LiDAR on the same routes (difference in steepest
     climb, and in which hills get flagged). LiDAR is used here only, never for routing.
   - Lanes: share of route length where OSM and NYC DOT agree on protected / painted / shared and on direction.

Run (once implemented): `uv run evals/run_evals.py`
