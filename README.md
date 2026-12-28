# IRAP | Industrial Equipment Reliability Analytics Platform

**An industrial fleet reliability command center.** IRAP brings asset condition, telemetry readings, failure events, maintenance actions and fleet-level reliability estimates into one responsive workspace.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white) ![Storage](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white) ![CI](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform/actions/workflows/ci.yml/badge.svg)

## Capabilities

- Fleet overview: availability estimate, monitored assets, condition exposure and overdue work.
- Asset register: register, search and filter equipment; track site, criticality, condition and service date.
- Condition monitoring: record temperature, vibration, pressure and current readings; inspect per-asset history and fleet trends.
- Batch telemetry ingestion with atomic writes, per-batch idempotency and replay conflict detection.
- Maintenance: create prioritised work orders, view due dates and mark work complete.
- Failure history: record failure modes, severity, incident notes, downtime and resolution.
- Reliability analytics: calculate availability, estimated MTBF/MTTR, condition bands and telemetry trends.
- CSV export with spreadsheet-formula neutralisation.
- Request correlation IDs and an application-level, append-only mutation audit trail.
- Separate liveness and database-aware readiness probes for container orchestration.
- Responsive dashboard with accessible labels, keyboard focus, inline validation and feedback.

The dashboard is served at / and the JSON API is versioned under /api/v1.

## Quick start

Requirements: Python 3.11 or newer.

~~~bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

python -m pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
~~~

Open http://127.0.0.1:8000. On first start the app creates data/irap.db and inserts a synthetic 12-asset example fleet when demo mode is enabled. Bootstrap only runs when the asset table is empty; a populated database is never reset.

## Configuration

Set environment variables in the process environment. Docker Compose reads a local .env file automatically; for direct local runs, export variables in your shell or use your platform's environment configuration.

| Variable | Default | Purpose |
|---|---|---|
| IRAP_DB_PATH | data/irap.db | SQLite database location |
| IRAP_DEMO_DATA | true | Insert synthetic data into an empty database |
| IRAP_API_KEY | empty | Optional shared API key; protects business API routes when set |
| IRAP_CORS_ORIGINS | empty | Comma-separated exact browser origins; wildcard is rejected |
| IRAP_LOG_LEVEL | INFO | Python log level |

Copy .env.example as a starting point for Docker Compose. Never place a real key in source control. When IRAP_API_KEY is set, send it as X-API-Key for all /api/v1/* endpoints except /api/v1/health. The dashboard's access-key dialog keeps it in tab-scoped sessionStorage.

For a new production database, set IRAP_DEMO_DATA=false. The seed data is only an example and is not live industrial telemetry.

## API reference

Interactive OpenAPI endpoints are not exposed in this starter. Core routes:

| Method | Route | Purpose |
|---|---|---|
| GET | /healthz, /api/v1/health | Liveness probes |
| GET | /readyz, /api/v1/health/ready | Database-aware readiness probes |
| GET | /api/v1/overview | Fleet summary |
| GET | /api/v1/assets | Asset list; q, site, status, page and page_size filters |
| POST | /api/v1/assets | Register an asset |
| GET | /api/v1/assets/{asset_id} | Asset details |
| PATCH | /api/v1/assets/{asset_id} | Update asset attributes |
| GET | /api/v1/assets/{asset_id}/readings | Asset reading history |
| POST | /api/v1/readings | Add one telemetry reading |
| POST | /api/v1/readings/batch | Atomically ingest 1–500 readings with an idempotency key |
| GET / POST | /api/v1/maintenance | List or create work orders |
| PATCH | /api/v1/maintenance/{work_order_id} | Change work-order status |
| GET / POST | /api/v1/events | List or record failure events |
| PATCH | /api/v1/events/{event_id} | Resolve or reopen an event |
| GET | /api/v1/analytics/reliability?days=30 | Reliability summary |
| GET | /api/v1/analytics/trends?days=14 | Daily telemetry averages |
| GET | /api/v1/export/assets.csv | Export asset inventory |
| GET | /api/v1/audit | Paginated mutation audit metadata; requires the API key when configured |

Input models reject unknown fields, enforce bounds and validate enumerated values. Duplicate serial numbers return HTTP 409; unknown asset/event/work-order identifiers return HTTP 404.

Example telemetry request:

~~~json
{
  "asset_id": "AST-1001",
  "metric": "vibration_mm_s",
  "value": 2.77,
  "source": "manual"
}
~~~

Supported metric names: temperature_c, vibration_mm_s, pressure_bar, current_a. Units are stored by the API, not supplied by the caller.

Batch ingestion accepts 1–500 readings in one transaction. Each batch must supply a unique `idempotency_key` (8–128 characters). Replaying the same key and payload returns the original readings with HTTP 200; reusing the key with a different payload returns HTTP 409. If any referenced asset is missing, the batch is rejected before writes are committed.

~~~json
{
  "idempotency_key": "gateway-01:batch-0001",
  "readings": [
    {
      "asset_id": "AST-1001",
      "metric": "temperature_c",
      "value": 68.25,
      "measured_at": "2026-12-28T08:00:00+05:30",
      "source": "gateway-01"
    }
  ]
}
~~~

## Reliability definitions

- Condition bands: healthy 80–100, watch 60–79.9, critical below 60.
- Availability: (registered asset scheduled hours minus recorded downtime) / registered asset scheduled hours over the requested window.
- MTBF: estimated fleet operating hours divided by recorded failure events in the window.
- MTTR: mean duration of resolved events. Open events contribute elapsed downtime to availability but are excluded from MTTR until resolved.
- Telemetry trend: arithmetic average by UTC day, metric and sample set.

These are transparent fleet-level estimates, not validated engineering thresholds. They do not account for site calendars, asset-specific operating hours, censored data or failure coding policies. Calibrate them using site definitions before operational, financial, safety or regulatory decisions.

## Engineering roadmap

See [the repository assessment and prioritized development roadmap](docs/ASSESSMENT_AND_ROADMAP.md) for the inspected baseline, implemented enhancements, and 34 follow-on opportunities.

## Architecture

~~~text
Browser dashboard (HTML / CSS / vanilla JavaScript)
                 | same-origin HTTP / JSON
                 v
              FastAPI
       Assets | Telemetry | Work orders | Events
                 |
                 v
         SQLite persistence
                 |
                 v
       Reliability calculations
~~~

- main.py: ASGI entry point and local runner.
- irap/main.py: API routes, security headers, API key check and static-file delivery.
- irap/database.py: SQLite schema, indexes and safe demo bootstrap.
- irap/schemas.py: strict Pydantic input models.
- irap/analytics.py: reliability and trend calculations.
- irap/static/: dashboard.
- tests/: API, persistence and analytics tests.

## Tests and quality

~~~bash
python -m pip install -r requirements-dev.txt
ruff check .
pytest -q
~~~

GitHub Actions runs lint and tests on Python 3.11, 3.12 and 3.13, and builds the Docker image. Dependabot checks Python and GitHub Actions dependencies weekly.

## Docker deployment

~~~bash
cp .env.example .env
# Set a unique IRAP_API_KEY and IRAP_DEMO_DATA=false before production use.
docker compose up --build -d
docker compose ps
~~~

Compose binds the service to 127.0.0.1 by default, runs as non-root, drops Linux capabilities, uses a read-only root filesystem and stores data in the named irap-data volume. The container runs one worker because the default SQLite configuration is intended for a modest single-instance workload.

Before remote access, put the service behind a trusted TLS reverse proxy and enterprise authentication boundary. Use a secret manager, encrypted durable storage, backups, retention rules, monitoring and network restrictions. Do not expose the container port directly to the public internet.

~~~bash
docker compose logs -f irap
docker compose down
~~~

docker compose down retains the named data volume. Do not add -v unless you intend to remove the persisted database.

## Troubleshooting

- Port conflict: set IRAP_PORT=8010 for Compose or choose another Uvicorn port.
- HTTP 401: confirm the runtime IRAP_API_KEY and browser-entered key match; restart after rotating the runtime key.
- Empty fleet: confirm IRAP_DB_PATH is writable; on a new demo instance leave IRAP_DEMO_DATA=true.
- No trend: submit readings through POST /api/v1/readings; only readings in the selected UTC window are shown.
- SQLite lock: use one app worker, avoid network filesystems and investigate long-lived readers.
- CORS issue: set explicit origins in IRAP_CORS_ORIGINS; wildcard origins are not supported.

## Security and limits

Read SECURITY.md. IRAP has optional shared-key protection and baseline API/browser hardening. It does not implement user accounts, roles, tenant isolation, immutable audit trails, PLC/SCADA connectors, CMMS/ERP integrations or high-availability database clustering. Supply these controls separately before using sensitive operational records.

## License

No license has been added. No rights are granted or changed by this implementation.
