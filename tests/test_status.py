import pytest
from fastapi.testclient import TestClient

from app.main import app

LATEST = "/api/systems/bench-power/latest"
EVENT = {
    "system_id": "bench-power",
    "status": "offline",
    "event_time": "2025-01-15T13:00:00+02:00",
}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_newer_event_replaces_the_seed_and_is_returned_in_utc(client):
    response = client.post("/api/events", json=EVENT)
    assert response.status_code == 200
    latest = {**EVENT, "event_time": "2025-01-15T11:00:00Z"}
    assert response.json() == {"updated": True, "latest": latest}
    assert client.get(LATEST).json()["latest"] == latest


@pytest.mark.parametrize(("field", "value"), [
    ("system_id", "unregistered-bench"),
    ("status", "running"),
    ("event_time", "2025-01-15T13:00:00"),
    ("event_time", "2025-02-30T13:00:00Z"),
    ("event_time", 1736946000),
    ("event_time", "2025-01-15T13:00:00+02:60"),
    ("event_time", "0001-01-01T00:00:00+01:00"),
])
def test_bad_event_does_not_change_the_latest_value(client, field, value):
    original = client.get(LATEST).json()
    response = client.post("/api/events", json={**EVENT, field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert response.json()["detail"][0]["msg"]
    assert client.get(LATEST).json() == original


def test_older_event_received_late_does_not_replace_the_latest(client):
    fresh = client.post("/api/events", json=EVENT).json()["latest"]
    older = {**EVENT, "event_time": "2025-01-15T14:00:00+04:00", "status": "warning"}
    response = client.post("/api/events", json=older)
    assert response.status_code == 200
    assert response.json() == {"updated": False, "latest": fresh}
    assert client.get(LATEST).json()["latest"] == fresh


def test_same_instant_with_other_offset_leaves_first_event_in_place(client):
    fresh = client.post("/api/events", json=EVENT).json()["latest"]
    tied = {**EVENT, "event_time": "2025-01-15T11:00:00Z", "status": "ok"}
    response = client.post("/api/events", json=tied)
    assert response.status_code == 200
    assert response.json() == {"updated": False, "latest": fresh}


def test_system_listing_empty_state_and_first_event(client):
    response = client.get("/api/systems")
    assert response.status_code == 200
    assert [row["system_id"] for row in response.json()] == ["bench-power", "air-loop", "light-rig"]
    path = "/api/systems/light-rig/latest"
    assert client.get(path).json() == {
        "system": {"system_id": "light-rig", "name": "Lighting rig"}, "latest": None,
    }
    assert client.post("/api/events", json={**EVENT, "system_id": "light-rig"}).json()["updated"]
    assert client.get(path).json()["latest"]["status"] == "offline"
    assert client.get("/api/systems/absent/latest").status_code == 404


def test_server_restart_restores_seed_data():
    with TestClient(app) as first:
        assert first.post("/api/events", json=EVENT).json()["updated"]
    with TestClient(app) as restarted:
        assert restarted.get(LATEST).json()["latest"]["status"] == "ok"
        assert restarted.get("/api/systems/light-rig/latest").json()["latest"] is None


def test_same_origin_serves_page_and_assets(client):
    assert "<title>Telemetry Status</title>" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
