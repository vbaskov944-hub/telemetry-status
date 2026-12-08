# Telemetry Status

Telemetry Status is a FastAPI demo that displays the latest event for one of three fictional lab-bench subsystems. Select a system in the browser or send an event directly to the API.

All telemetry data is synthetic and was generated for this demo. It was not collected from onboard systems.

## Start the demo

From the repository root, with Docker and Docker Compose installed:

```sh
docker compose up --build
```

Open [127.0.0.1:8002](http://127.0.0.1:8002). Choose a subsystem and use **Refresh status** after posting an event. Lighting rig starts without any events so the empty state is visible on first run.

## Use the API

| Method and path | Result |
| --- | --- |
| `GET /api/systems` | Available system IDs and display names |
| `GET /api/systems/{system_id}/latest` | The system and its latest event, or `latest: null` for a known system with no events. An unknown ID returns HTTP 404. |
| `POST /api/events` | Accepts a JSON event and returns HTTP 200 with `updated` and the latest event, or HTTP 422 with validation details. |

Post a newer event for a system:

```sh
curl -i http://127.0.0.1:8002/api/events \
  -H 'Content-Type: application/json' \
  -d '{"system_id":"bench-power","status":"offline","event_time":"2025-01-15T13:00:00+02:00"}'
curl -i http://127.0.0.1:8002/api/systems/bench-power/latest
```

On a fresh run, the POST returns `updated: true` and the new event with `event_time` in UTC. The GET shows the same event. Try submitting the same status with a timestamp that lacks a zone:

```sh
curl -i http://127.0.0.1:8002/api/events \
  -H 'Content-Type: application/json' \
  -d '{"system_id":"bench-power","status":"offline","event_time":"2025-01-15T13:00:00"}'
```

The API returns HTTP 422 and identifies `event_time` in the error details.

## Validation and event ordering

| Field | Accepted values |
| --- | --- |
| `system_id` | `bench-power`, `air-loop`, or `light-rig` |
| `status` | `ok`, `warning`, or `offline` |
| `event_time` | A calendar timestamp in ISO 8601 extended format with seconds and a timezone, e.g. `2025-01-15T10:00:00Z` or `2025-01-15T10:00:00.123+01:00`. Fractional seconds are optional, up to six digits. |

All three fields are required. Additional fields are rejected. The API converts accepted times to UTC and compares the event timestamps. Older events return `updated: false`; an equal timestamp also keeps the first accepted event at that instant. An invalid event leaves the state untouched.

The server validates every submission because any client can call the API directly. Centralizing validation and timestamp comparison gives every client the same result.

The demo keeps only the latest event per system in memory and runs as a single process. Restarting it discards ingested events and reloads the examples for Bench power and Air circulation. Lighting rig starts empty.

## Test or run without Docker

Use Python 3.12 from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```
