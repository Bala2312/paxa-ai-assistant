import asyncio
import os
import re
import secrets
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core import config, security
from core.errors import PaxaError
from core.inbox import InboxDigest
from core.orchestrator import Orchestrator
from core.timeutil import now, parse_time
from services.db_service import DbStore, init_db
from services.demo_service import SAMPLE_DIGEST, DemoProvider, MemoryStore
from services.google_service import GoogleProvider

OWNER_COOKIE, DEMO_COOKIE = "paxa_owner", "paxa_demo"

owner = Orchestrator(GoogleProvider(), DbStore())
digest = InboxDigest(owner)
demos: OrderedDict[str, tuple[float, Orchestrator]] = OrderedDict()
DEMO_SECONDS, MAX_DEMOS = 2 * 3600, 200

login_by_ip = security.RateLimit(5, 900)
login_overall = security.RateLimit(100, 900)
demo_chat_by_ip = security.RateLimit(20, 3600)
demo_chat_overall = security.RateLimit(100, 3600)
demo_chat_burst = security.RateLimit(6, 60)  # keeps AI capacity free for the owner


async def inbox_watch():
    while True:
        try:
            await digest.check()
        except Exception as error:
            print(f"Inbox check failed: {type(error).__name__}: {error}")
        await asyncio.sleep(config.INBOX_WATCH_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if config.PASSWORD and not config.OWNER_ENABLED:
        print(f"PAXA_PASSWORD is too short (minimum {config.MIN_PASSWORD_LENGTH} characters). Only sample data is available.")
    watch = config.INBOX_WATCH and config.OWNER_ENABLED and owner.provider.configured
    job = asyncio.create_task(inbox_watch()) if watch else None
    yield
    if job:
        job.cancel()


app = FastAPI(title="PAXA", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(PaxaError)
async def show_problem(request: Request, error: PaxaError):
    return JSONResponse({"detail": str(error)}, status_code=422)


def client_ip(request: Request) -> str:
    # Render puts every visitor behind Cloudflare, which sets this header itself.
    if os.getenv("RENDER"):
        return request.headers.get("cf-connecting-ip") or request.client.host
    return request.client.host


def is_owner(request: Request) -> bool:
    return security.owner_cookie_ok(request.cookies.get(OWNER_COOKIE))


def set_cookie(request: Request, response: Response, name: str, value: str, seconds: int):
    response.set_cookie(name, value, max_age=seconds, httponly=True, samesite="strict", secure=request.url.scheme == "https")


def workspace(request: Request, response: Response) -> Orchestrator:
    """The owner's real accounts when signed in, otherwise a private set of sample data."""
    if is_owner(request):
        return owner
    clock = time.monotonic()
    while demos and next(iter(demos.values()))[0] < clock - DEMO_SECONDS:
        demos.popitem(last=False)
    key = request.cookies.get(DEMO_COOKIE, "")
    if key not in demos:
        key = secrets.token_urlsafe(24)
        set_cookie(request, response, DEMO_COOKIE, key, DEMO_SECONDS)
        while len(demos) >= MAX_DEMOS:
            demos.popitem(last=False)
        demos[key] = (clock, Orchestrator(DemoProvider(), MemoryStore()))
    demos[key] = (clock, demos[key][1])
    demos.move_to_end(key)
    return demos[key][1]


Space = Annotated[Orchestrator, Depends(workspace)]
Email = Annotated[str, Field(max_length=254, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")]


class Login(BaseModel):
    password: str = Field(max_length=200)


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class NewTask(BaseModel):
    description: str = Field(min_length=1, max_length=300)


class Schedule(BaseModel):
    start: str = Field(max_length=40)


class SendEmail(BaseModel):
    to: Email
    subject: str = Field(max_length=300)
    body: str = Field(min_length=1, max_length=20000)
    reply_to: str | None = Field(default=None, max_length=100)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/v1/session")
def session(request: Request):
    return {"mode": "owner" if is_owner(request) else "demo", "sign_in_available": config.OWNER_ENABLED}


@app.post("/api/v1/login")
def login(data: Login, request: Request, response: Response):
    if not config.OWNER_ENABLED:
        raise HTTPException(403, "Sign-in is off. Set PAXA_PASSWORD on the server to turn it on.")
    if not login_by_ip.allow(client_ip(request)) or not login_overall.allow("all"):
        raise HTTPException(429, "Too many attempts. Wait 15 minutes, then try again.")
    if not security.password_ok(data.password):
        raise HTTPException(401, "That password isn't right.")
    set_cookie(request, response, OWNER_COOKIE, security.new_owner_cookie(), security.SESSION_SECONDS)
    return {"mode": "owner"}


@app.post("/api/v1/logout")
def logout(response: Response):
    response.delete_cookie(OWNER_COOKIE)
    return {"mode": "demo"}


@app.get("/api/v1/today")
async def today(space: Space):
    """Tasks and calendar for the dial. A Google problem must not hide the tasks."""
    result = {"now": now().isoformat(), "tasks": await asyncio.to_thread(space.store.tasks), "events": [], "problem": None}
    try:
        result["events"] = await space.calendar.day(now())
    except PaxaError as error:
        result["problem"] = str(error)
    return result


@app.get("/api/v1/inbox")
def inbox(space: Space):
    """The latest email summary. Visitors get a ready-made one, so it costs no AI calls."""
    if space is not owner:
        return {"on": True, "items": SAMPLE_DIGEST, "checked_at": now().isoformat(), "problem": None}
    return {"on": config.INBOX_WATCH, **digest.view()}


@app.post("/api/v1/chat")
async def chat(data: Chat, request: Request, space: Space):
    if space is not owner:
        if not demo_chat_burst.allow("all"):
            raise HTTPException(429, "The sample version is busy. Try again in a minute.")
        if not (demo_chat_by_ip.allow(client_ip(request)) and demo_chat_overall.allow("all")):
            raise HTTPException(429, "The sample version has reached its hourly limit. Try again later.")
    return await space.handle(data.message.strip() or "Hello")


@app.post("/api/v1/tasks", status_code=201)
async def add_task(data: NewTask, space: Space):
    return await space.tasks.add(data.description.strip())


@app.post("/api/v1/tasks/{task_id}/complete")
def complete_task(task_id: int, space: Space):
    if not space.store.set_task(task_id, "Completed"):
        raise HTTPException(404, "That task is no longer open.")
    return {"done": True}


@app.delete("/api/v1/tasks/{task_id}")
async def delete_task(task_id: int, space: Space):
    if not await space.tasks.delete(task_id):
        raise HTTPException(404, "That task no longer exists.")
    return {"deleted": True}


@app.post("/api/v1/tasks/{task_id}/schedule")
async def schedule_task(task_id: int, data: Schedule, space: Space):
    tasks = await asyncio.to_thread(space.store.tasks)
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(404, "That task is no longer open.")
    result = await space.calendar.schedule(task["description"], parse_time(data.start))
    if result.get("conflict"):
        raise HTTPException(409, re.sub(r"\*\*", "", result["reply"]))
    await asyncio.to_thread(space.store.set_task, task_id, "Scheduled", result["event"]["start"])
    if task["event_id"]:  # the booking replaces the task's all-day entry
        await asyncio.to_thread(space.provider.delete_event, task["event_id"])
    return result


@app.delete("/api/v1/events/{event_id}")
async def delete_event(event_id: str, space: Space):
    await asyncio.to_thread(space.provider.delete_event, event_id)
    return {"deleted": True}


@app.post("/api/v1/email")
async def send_email(data: SendEmail, space: Space):
    subject = " ".join(data.subject.split())
    await asyncio.to_thread(space.provider.send_email, data.to, subject, data.body, data.reply_to)
    return {"sent": True, "simulated": space is not owner}


app.mount("/", StaticFiles(directory=config.ROOT / "web", html=True), name="web")
