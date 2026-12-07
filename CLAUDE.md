# CLAUDE.md

Guidance for Claude Code in this repo. This is Claire's capstone for the agents class: a bike-only route planner for new Citi Bike riders, covering all five NYC boroughs.

## Hard rules

1. **Never write, edit, rewrite, polish, paraphrase or suggest wording for `DESIGN.md`.** The assignment requires it to be written by hand without AI, and it is checked with Pangram. Do not create the file, add a template to it, fill in sections, or "fix" typos in it. Don't put DESIGN.md-ready prose anywhere else either (commit messages, comments or docs meant to be pasted in). If Claire asks for feedback on it, comment on substance only ("the critic's retry rule isn't explained") and leave every word change to her. You may read it, and you may run `wc -w DESIGN.md` (the cap is 1,000 words).
2. **Never commit secrets.** API keys live only in `.env` (gitignored) locally and in Secret Manager on Cloud Run. Never print keys in logs, tests, fixtures, the README or commit messages. Add new keys to `.env.example` with an empty value. Check `git diff --staged` for keys before committing.
3. **Leave `rollerblade-router` (Project 1) untouched.** Copy from it if needed, but never push to it.
4. **Ask before pushing** to `main`, changing Cloud Run or GCP settings, or adding grader collaborators.

## Scope

- **In scope:** bikes only, NYC only, all five boroughs. The region selector shows NYC; other cities appear as "coming soon" only.
- **Out of scope:** skating, hiking, the day planner, live turn-by-turn navigation, pushing routes to Strava or AllTrails (they have no create-route API), and VLM street-imagery analysis.
- **Trip shape:** the rider finds a bike near the start in the Citi Bike app, rides the route that best fits their survey, docks near the destination where there are open slots, then walks the rest. Only the end dock is planned (the app shows bikes, not room to dock). Staten Island has no Citi Bike, so routes there have no dock legs.
- **Only new work is graded.** Code reused from Project 1 doesn't count. Put effort into the new features below, not into polishing reused code.

## Deadline

- **Repo due Wednesday 12/9 at 11:59 pm.** Submit the GitHub URL on Courseworks.
- **Demo Thursday 12/10.** It's 4 minutes plus 1 minute of questions, shark-tank style. Have a finished run open in another tab.
- Prefer a working, deployed slice over a broad, half-built one. When time is short, cut features rather than leave the deploy broken.

## Submission checklist

The graders check these, so keep them true:

- [ ] `README.md` describes the project and links the deployed URL.
- [ ] `README.md` lists **three grader tasks**, each with exact steps and what the grader should see. Graders wait at most 5 minutes per task.
- [ ] `README.md` lists **each class concept and the file where it lives**.
- [ ] `DESIGN.md` exists and is hand-written by Claire (see hard rule 1).
- [ ] `submission.json` sits at the root: `{"deploy_url": "...", "authors": ["ceg2225"]}`.
- [ ] Deployed to Cloud Run with continuous deployment from GitHub, and kept running until grades are out.
- [ ] Private repo collaborators added: codeboi07, bhuvighosh3, nniishhh, x. Claire does this herself.

## Class concepts

At least three concepts are required, from at least two groups, and each must be new to Project 1 or a rethink of how Project 1 used it. Project 1 already used tool calling, `RunHooks` and `SQLiteSession`, so those don't count as they are. Planned:

| Concept | Group | Where |
|---|---|---|
| Structured output | Tools and Harnesses | `rider_profile.py` (`ProfileTweaks`, `RiderProfile`); `route_agents/critic.py` (`CriticVerdict`) |
| Generator/Critic | Multi-Agent | `route_agents/planner.py` and `route_agents/critic.py`, at most `MAX_ROUNDS` round trips |
| Human-in-the-loop approval | Tools and Harnesses | `gpx.py` plus `POST /routes/{id}/approve`. Export returns 403 until the route is approved |
| Offline eval suite | Evaluation | `evals/` (`cases.jsonl`, `run_evals.py`) |

Each concept must be visible in the running app and easy to point to. When one is added or moved, update the README's concept table in the same change.

GPX export is serialization, not structured output. Don't describe it as structured output.

## Architecture

The code is flat Python modules, the same layout as Project 1.

- `app.py`: FastAPI app. Endpoints are `/chat`, `/chat/stream`, `/routes/{id}`, `/profile`, `/routes/{id}/approve`, `/routes/{id}/gpx` and `/clear`.
- `tools.py`: the planner's tools (`plan_bike_route`, `get_grade_details`, `find_place`). They return JSON strings for the model to read. Route geometry stays on the server in `ROUTES`.
- `route_agents/`: the planner and critic. Never name a package `agents`, because that is the OpenAI Agents SDK's import name.
- `stadia.py` (Valhalla routing and Pelias geocoding), `geoclient.py` (NYC Geoclient) and `places.py` (lookup order and service area).
- `grade.py`: grade math on routes resampled every 5 m. `elevation.py`: raster sampler for USGS 3DEP 10 m. `bridges.py`: rebuilds elevation across bridges from LION bridge segments and LiDAR deck heights, because bare-earth models drop bridge decks.
- `bike_lanes.py`: NYC DOT lanes, direction-aware. `osm_lanes.py`: OSM fallback. Every route reports which lane source it used.
- `citibike.py`: Citi Bike's live GBFS feed. Cache it for 60 seconds at most.
- `scenery.py`: how green a route is, from NYC Parks trees and park boundaries plus DOT greenways (built by `scripts/prep_scenery.py`).
- `index.html`: Leaflet map UI with no build step.
- Model: Gemini on Vertex AI through LiteLLM (`MODEL` env var, default `vertex_ai/gemini-3.5-flash`). Auth comes from gcloud, not an API key.

Data rules:

- Use the city's own data where it exists, with a national or OSM fallback, and say which source was used.
- Never invent grades, lanes or coordinates. Missing data is reported as a gap, not filled in.
- **LiDAR has two uses only:** ground truth for the eval (compared against USGS), and bridge deck heights for routing (class 17 "bridge deck" points from the 2017 point cloud, built by `scripts/prep_bridge_decks.py`). Everything else in routing uses USGS 10 m, so other cities can swap in their own deck source.

## Commands

```bash
uv sync                               # install
uv run pytest                         # unit tests: offline, no keys needed
uv run pytest tests/test_grade.py -k descent   # one file or one test
uv run scripts/smoke.py               # checks live keys and data (needs .env)
uv run scripts/prep_data.py           # builds data/ (gitignored)
uv run app.py                         # http://localhost:8000
uv run scripts/chat_cli.py "question" # terminal chat with the agent
uv run evals/run_evals.py             # offline eval suite
bash scripts/setup_gcp.sh             # one-time GCP bucket, secrets and IAM (ask first)
```

## Working conventions

- Tests stay offline. Fake HTTP the way `tests/test_stadia.py` does, and fake elevation the way `tests/test_tools.py` does. Add a test with each new feature, and run `uv run pytest` before saying a change works.
- After a test fails, re-run only the failing tests while fixing it, then run the full suite once at the end.
- Tool error messages are written for the model to act on: they say what to try next.
- Keep stubs honest. Raise `NotImplementedError`, or return a clearly labeled placeholder. Never return fake data that looks real.
- `data/` is too big for git and lives in a Cloud Storage bucket mounted at `/data` on Cloud Run (`DATA_DIR=/data`). Cloud Run runs a single instance, because routes and approvals are held in memory.
- Write commit messages in plain language describing what changed. Small, frequent commits are fine.
- Credit Project 1 (rollerblade-router) in the README for any code carried over.
