from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from lead_automation.crm import IdentityConflict, capture, database_path, initialize, transaction
from lead_automation.intake import InstagramPayload, LeadEvent, WebsitePayload


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.database = database_path()
    initialize(app.state.database)
    yield


app = FastAPI(title="Lead Automation", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def accept(event: LeadEvent) -> dict:
    try:
        with transaction(app.state.database) as db:
            lead_id, replay = capture(db, event)
    except IdentityConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"lead_id": lead_id, "replay": replay}


@app.post("/webhooks/website", status_code=202)
def website(payload: WebsitePayload) -> dict:
    return accept(payload.normalize())


@app.post("/webhooks/instagram", status_code=202)
def instagram(payload: InstagramPayload) -> dict:
    return accept(payload.normalize())
