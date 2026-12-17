import asyncio
import os
import sqlite3
from contextlib import asynccontextmanager, suppress
from secrets import compare_digest

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic

from lead_automation.crm import IdentityConflict, capture, database_path, initialize, transaction
from lead_automation.intake import InstagramPayload, LeadEvent, WebsitePayload
from lead_automation.review import ReviewAction, dashboard, review_action
from lead_automation.workflow import guard_intake, initialize_workflow, run_cycle


async def worker(path: str):
    while True:
        try:
            await asyncio.to_thread(run_cycle, path)
        except sqlite3.Error:
            # The durable event lease permits another attempt after the database recovers.
            pass
        await asyncio.sleep(0.5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.database = database_path()
    initialize(app.state.database)
    initialize_workflow(app.state.database)
    task = asyncio.create_task(worker(app.state.database))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Lead Automation", lifespan=lifespan)
demo_auth = HTTPBasic(auto_error=False)


@app.middleware("http")
async def protect_hosted_demo(request: Request, call_next):
    password = os.getenv("LEAD_DEMO_PASSWORD")
    if not password or request.url.path == "/health":
        return await call_next(request)

    try:
        credentials = await demo_auth(request)
    except HTTPException:
        credentials = None
    if credentials is not None:
        expected_user = compare_digest(credentials.username.encode(), b"demo")
        expected_password = compare_digest(credentials.password.encode(), password.encode())
        if expected_user and expected_password:
            return await call_next(request)

    return JSONResponse(
        {"detail": "Demo sign-in required"},
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="Lead Automation Demo"'},
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def accept(event: LeadEvent) -> dict:
    try:
        with transaction(app.state.database) as db:
            lead_id, replay = capture(db, event)
            if not replay:
                guard_intake(db, lead_id, event.message)
    except sqlite3.Error as exc:
        raise HTTPException(503, "CRM unavailable; retry this event", headers={"Retry-After": "2"}) from exc
    except IdentityConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"lead_id": lead_id, "replay": replay}


@app.post("/webhooks/website", status_code=202)
def website(payload: WebsitePayload) -> dict:
    return accept(payload.normalize())


@app.post("/webhooks/instagram", status_code=202)
def instagram(payload: InstagramPayload) -> dict:
    return accept(payload.normalize())


@app.get("/", response_class=HTMLResponse)
def review_dashboard() -> str:
    with transaction(app.state.database) as db:
        return dashboard(db)


@app.post("/review/{lead_id}")
def update_review(lead_id: str, action: ReviewAction) -> dict:
    try:
        with transaction(app.state.database) as db:
            review_action(db, lead_id, action)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"updated": True}
