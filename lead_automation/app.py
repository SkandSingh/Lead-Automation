import asyncio
import json
import sqlite3
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse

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


@app.get("/", response_class=FileResponse, include_in_schema=False)
def walkthrough() -> FileResponse:
    return FileResponse(Path(__file__).with_name("walkthrough.html"), media_type="text/html")


@app.get("/crm", response_class=HTMLResponse)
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


@app.get("/demo/leads/{lead_id}", include_in_schema=False)
def demo_lead(
    lead_id: UUID,
    source: Literal["website", "instagram"],
    event_id: Annotated[str, Query(min_length=1, max_length=128)],
) -> dict:
    with transaction(app.state.database) as db:
        event = db.execute(
            "SELECT state FROM events WHERE lead_id=? AND source=? AND event_id=?",
            (lead_id.hex, source, event_id),
        ).fetchone()
        if event is None:
            raise HTTPException(404, "Demo event not found")
        lead = db.execute(
            "SELECT score,status,reason,confidence FROM leads WHERE id=?", (lead_id.hex,)
        ).fetchone()
        messages = db.execute(
            "SELECT kind,state,body FROM outbox WHERE lead_id=? ORDER BY id", (lead_id.hex,)
        ).fetchall()
        booking = db.execute(
            "SELECT starts_at,platform FROM bookings WHERE lead_id=?", (lead_id.hex,)
        ).fetchone()
    return {
        "event_state": event["state"],
        "lead": dict(lead),
        "messages": [dict(message) for message in messages],
        "booking": dict(booking) if booking else None,
    }


@app.get("/demo/evaluation", include_in_schema=False)
def demo_evaluation() -> list[dict]:
    metrics = Path(__file__).resolve().parent.parent / "evaluation/gemini/metrics.json"
    return [
        {
            "mode": run["mode"], "cases": run["case_count"], "score": run["score_accuracy"],
            "hot": run["per_class"]["Hot"]["recall"], "routing": run["routing_accuracy"],
            "extraction": run["field_accuracy"],
        }
        for run in json.loads(metrics.read_text())
    ]
