import asyncio
import json
import time
import uuid
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from agents import RunHooks, SQLiteSession, set_tracing_disabled
from agents.exceptions import MaxTurnsExceeded
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel

# Read STADIA_API_KEY and NYC_GEOCLIENT_KEY from .env when running locally.
# Adapted from Project 1 (rollerblade-router): same FastAPI shell, streaming, and session store.
load_dotenv()

import gpx  # noqa: E402
import rider_profile  # noqa: E402
from route_agents import profile_reader  # noqa: E402
import tools  # noqa: E402  (reads keys from the environment)
from route_agents import critic  # noqa: E402
from route_agents import planner  # noqa: E402
from route_agents.planner import build_planner  # noqa: E402

# Traces upload to OpenAI by default, which needs an OpenAI key. We're on Gemini.
set_tracing_disabled(True)

# Every answer goes through the planner/critic loop: the planner proposes, the critic checks it
# against the rider's profile, at most critic.MAX_ROUNDS planner runs per message.
agent = build_planner()


class RecordToolCalls(RunHooks):
    """Watches the run and records each tool call, for the page to show.

    Make a new one per request: it holds this run's calls. Given a queue, it also reports each call
    as it starts and ends, so the page can show them while the agent is still working.
    """

    def __init__(self, events: asyncio.Queue | None = None):
        self.tool_calls = []
        self.events = events

    async def on_tool_start(self, context, agent, tool):
        if self.events:
            # For a function tool, context is a ToolContext: it carries the call's id and arguments.
            await self.events.put({"type": "tool_start", "id": context.tool_call_id, "name": tool.name,
                                   "args": json.loads(context.tool_arguments)})

    async def on_tool_end(self, context, agent, tool, result):
        call = {"name": tool.name, "args": json.loads(context.tool_arguments), "result": result}
        self.tool_calls.append(call)
        if self.events:
            await self.events.put({"type": "tool_end", "id": context.tool_call_id, **call})


def lost_history_note(trip: str) -> str:
    """For a rider whose session is gone (a new deploy or an idle restart wipes memory): the planner
    gets the trip, so it re-plans instead of asking where they're going."""
    return (f"(Note from the app: this chat's earlier messages and routes were lost when the server "
            f"restarted. The rider's trip is {trip}. If they refer to earlier routes, re-plan this trip "
            f"with plan_bike_route and say the earlier routes had expired.)\n\nRider: ")


def log_tokens(endpoint: str, tally_token) -> None:
    """One log line per request with its model token use by agent (Cloud Run keeps stdout as logs)."""
    print(json.dumps({"tokens": endpoint, **(planner.TOKENS.get() or {})}), flush=True)
    planner.TOKENS.reset(tally_token)


# --- Session Store ---

# Every session lives in one SQLite file. On Cloud Run the filesystem is in memory, so this
# lasts as long as the instance. Planned routes live in tools.ROUTES, also in memory.
SESSIONS_DB = "conversations.db"

# --- FastAPI App ---

app = FastAPI()


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    profile: rider_profile.RiderProfile | None = None  # from POST /profile; the page sends it every time
    trip: str | None = None  # "Columbus Circle to Chelsea Piers": lets the planner pick up after a restart


class ChatResponse(BaseModel):
    response: str
    session_id: str
    tool_calls: list[dict]
    reviews: list[critic.CriticVerdict] = []  # the critic's verdict on each round, in order


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "index.html")


async def run_chat(request: ChatRequest, hooks: RecordToolCalls) -> ChatResponse:
    # Get or create the session. A new SQLiteSession on the same file sees the same history.
    session_id = request.session_id or str(uuid.uuid4())
    session = SQLiteSession(session_id, SESSIONS_DB)
    token = tools.PROFILE.set(request.profile)  # the tools fall back to it; reset when this request ends
    tally = planner.TOKENS.set({})
    reviews: list[critic.CriticVerdict] = []

    async def emit(event: dict):
        if hooks.events:
            await hooks.events.put(event)

    try:
        # Planner and critic take turns. The session loads and saves the planner's history (the
        # critic's feedback included). The profile is the run context, so the planner's
        # instructions describe this rider.
        message = request.message
        if request.session_id and request.trip and not await session.get_items(limit=1):
            message = lost_history_note(request.trip) + message
        response, reviews = await critic.plan_with_review(agent, message, session, hooks,
                                                          request.profile, emit)
    except MaxTurnsExceeded:
        response = ("I checked a lot of routes without settling on an answer. Try narrowing it down: "
                    "a neighborhood, a start point, or a shorter distance.")
    except Exception as e:
        # Auth, billing, a model that is not running: show it in the chat, not as a 500.
        response = f"Model call failed: {type(e).__name__}: {str(e)[:300]}"
    finally:
        tools.PROFILE.reset(token)
        log_tokens("/chat", tally)
    return ChatResponse(response=response, session_id=session_id, tool_calls=hooks.tool_calls, reviews=reviews)


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    return await run_chat(request, RecordToolCalls())


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """Like /chat, but streams one JSON object per line as the agents work: tool_start and
    tool_end for each tool call, review for each critic verdict, then a final "done" line carrying
    the same body /chat returns."""
    events: asyncio.Queue = asyncio.Queue()

    async def lines():
        task = asyncio.create_task(run_chat(request, RecordToolCalls(events)))
        started = time.monotonic()
        while not (task.done() and events.empty()):
            try:
                event = await asyncio.wait_for(events.get(), timeout=0.25)
            except asyncio.TimeoutError:
                continue
            event["t"] = round(time.monotonic() - started, 1)  # seconds since the request began
            yield json.dumps(event, default=str) + "\n"
        yield json.dumps({"type": "done", **task.result().model_dump()}, default=str) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.get("/routes/{route_id}")
def get_route(route_id: str):
    """A planned route as GeoJSON for the map, colored by grade and bike facility."""
    geojson = tools.route_geojson(route_id)
    if geojson is None:
        raise HTTPException(404, f"route_id {route_id} not found (routes are kept in memory).")
    # What the rider must see before approving the route for export, and whether they already did.
    geojson["properties"]["approval"] = {"warnings": gpx.warnings(tools.ROUTES[route_id]),
                                         "approved": gpx.APPROVED.get(route_id)}
    return geojson


class ProfileResponse(BaseModel):
    profile: rider_profile.RiderProfile
    tweaks: rider_profile.ProfileTweaks | None = None  # the model's structured reading of the notes
    notes_error: str | None = None  # the notes couldn't be read; the profile is from the scores alone


@app.post("/profile", response_model=ProfileResponse)
async def make_profile(answers: rider_profile.SurveyAnswers):
    """Survey answers to a rider profile: scores map to numbers in code, notes go to the model."""
    profile = rider_profile.from_survey(answers)
    if not answers.notes.strip():
        return ProfileResponse(profile=profile)
    tally = planner.TOKENS.set({})
    try:
        tweaks = await profile_reader.read_notes(answers.notes)
    except Exception as e:
        return ProfileResponse(profile=profile, notes_error=f"{type(e).__name__}: {str(e)[:200]}")
    finally:
        log_tokens("/profile", tally)
    return ProfileResponse(profile=rider_profile.apply_tweaks(profile, tweaks), tweaks=tweaks)


@app.post("/routes/{route_id}/approve")
def approve_route(route_id: str):
    """The rider approves a route, with its warnings in view; only approved routes can be exported."""
    record = tools.ROUTES.get(route_id)
    if record is None:
        raise HTTPException(404, f"route_id {route_id} not found.")
    return {"status": "approved", "route_id": route_id, **gpx.approve(route_id, record)}


@app.get("/routes/{route_id}/gpx")
def export_gpx(route_id: str):
    record = tools.ROUTES.get(route_id)
    if record is None:
        raise HTTPException(404, f"route_id {route_id} not found.")
    try:
        body = gpx.to_gpx(route_id, record)
    except gpx.NotApproved as e:
        raise HTTPException(403, str(e))
    return Response(body, media_type="application/gpx+xml",
                    headers={"Content-Disposition": f'attachment; filename="route-{route_id}.gpx"'})


EVAL_REPORT = Path(__file__).parent / "evals" / "results" / "report.html"


@app.get("/evals")
def eval_report():
    """The latest offline eval (evals/run_evals.py): this app vs plain routing and Google, survey sweeps,
    and the planner/critic agents. Committed with the code, so the deployed app shows the same run."""
    if not EVAL_REPORT.exists():
        raise HTTPException(404, "No eval results yet: run uv run evals/run_evals.py")
    return FileResponse(EVAL_REPORT)


@app.post("/clear")
async def clear(session_id: str | None = None):
    if session_id:
        await SQLiteSession(session_id, SESSIONS_DB).clear_session()
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
