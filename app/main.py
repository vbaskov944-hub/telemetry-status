import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, field_validator

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = {
    "bench-power": "Bench power",
    "air-loop": "Air circulation",
    "light-rig": "Lighting rig",
}
TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    system_id: str
    status: Literal["ok", "warning", "offline"]
    event_time: datetime

    @field_validator("system_id")
    @classmethod
    def validate_system(cls, value):
        if value not in SYSTEMS:
            raise ValueError(f"Unknown system. Use one of: {', '.join(SYSTEMS)}.")
        return value

    @field_validator("event_time", mode="before")
    @classmethod
    def validate_time(cls, value):
        message = "Use ISO 8601 date and time with a timezone, e.g. 2025-01-15T10:00:00Z."
        if not isinstance(value, str) or not TIMESTAMP.fullmatch(value):
            raise ValueError(message)
        try:
            return datetime.fromisoformat(value).astimezone(timezone.utc)
        except (ValueError, OverflowError) as error:
            raise ValueError(message) from error


class System(BaseModel):
    system_id: str
    name: str


class LatestStatus(BaseModel):
    system: System
    latest: Event | None


class IngestResult(BaseModel):
    updated: bool
    latest: Event


def describe_system(system_id):
    return System(system_id=system_id, name=SYSTEMS[system_id])


class StatusStore:
    def __init__(self):
        examples = (
            Event(system_id="bench-power", status="ok", event_time="2025-01-15T10:00:00Z"),
            Event(system_id="air-loop", status="warning", event_time="2025-01-15T10:02:00Z"),
        )
        self.latest = {event.system_id: event for event in examples}
        self.lock = Lock()

    def get_latest(self, system_id):
        with self.lock:
            return self.latest.get(system_id)

    def ingest(self, event):
        with self.lock:
            current = self.latest.get(event.system_id)
            if current is None or event.event_time > current.event_time:
                self.latest[event.system_id] = event
                return IngestResult(updated=True, latest=event)
            return IngestResult(updated=False, latest=current)


@asynccontextmanager
async def lifespan(application):
    application.state.status = StatusStore()
    yield


app = FastAPI(title="Telemetry Status", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/systems", response_model=list[System])
def list_systems():
    return [describe_system(system_id) for system_id in SYSTEMS]


@app.get("/api/systems/{system_id}/latest", response_model=LatestStatus)
def latest_status(system_id: str, request: Request):
    if system_id not in SYSTEMS:
        raise HTTPException(404, detail=f"Unknown system: {system_id}.")
    return LatestStatus(
        system=describe_system(system_id),
        latest=request.app.state.status.get_latest(system_id),
    )


@app.post("/api/events", response_model=IngestResult)
def ingest_event(event: Event, request: Request):
    return request.app.state.status.ingest(event)
