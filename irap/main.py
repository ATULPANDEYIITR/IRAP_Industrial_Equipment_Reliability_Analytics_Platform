"""IRAP FastAPI application."""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import logging
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .analytics import reliability_summary, telemetry_trend
from .database import connect_database, initialize_database, seed_demo_data
from .audit import router as audit_router
from .health import router as health_router
from .schemas import (AssetCreate, AssetUpdate, FailureEventCreate, FailureEventUpdate,
                      MaintenanceCreate, MaintenanceUpdate, ReadingBatchCreate, ReadingCreate)

logger = logging.getLogger("irap")
STATIC_DIR = Path(__file__).parent / "static"
UNITS = {"temperature_c": "°C", "vibration_mm_s": "mm/s", "pressure_bar": "bar", "current_a": "A"}


def _utc_stamp(value: datetime | None = None) -> str:
    moment = value or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _row_dict(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in row.keys()}


def _connection(request: Request) -> Generator[sqlite3.Connection, None, None]:
    connection = connect_database(request.app.state.database_path)
    try:
        yield connection
    finally:
        connection.close()


def _safe_csv_cell(value: object) -> object:
    """Prevent spreadsheet formula execution when CSV is opened by office software."""
    if isinstance(value, str) and (value[:1] in ("\t", "\r") or value.lstrip(" \t\r\n")[:1] in ("=", "+", "-", "@")):
        return "'" + value
    return value


def create_app(database_path: str | Path | None = None, seed_demo: bool | None = None) -> FastAPI:
    db_path = Path(database_path or os.getenv("IRAP_DB_PATH", "data/irap.db"))
    seed_enabled = seed_demo if seed_demo is not None else os.getenv("IRAP_DEMO_DATA", "true").lower() in {"1", "true", "yes"}
    api_key = os.getenv("IRAP_API_KEY", "")
    log_level = os.getenv("IRAP_LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=getattr(logging, log_level, logging.INFO),
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        initialize_database(db_path)
        if seed_enabled:
            seed_demo_data(db_path)
        yield

    application = FastAPI(title="IRAP | Industrial Reliability Analytics", version="1.0.0",
                          description="Fleet health, telemetry, maintenance and reliability analytics.",
                          docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    application.state.database_path = db_path
    application.include_router(audit_router)
    application.include_router(health_router)

    allowed_origins = [origin.strip() for origin in os.getenv("IRAP_CORS_ORIGINS", "").split(",") if origin.strip()]
    if "*" in allowed_origins:
        raise RuntimeError("IRAP_CORS_ORIGINS must list explicit origins; wildcard CORS is not supported.")
    if allowed_origins:
        application.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=False,
                                   allow_methods=["GET", "POST", "PATCH"], allow_headers=["Content-Type", "X-API-Key"])

    @application.middleware("http")
    async def security_headers_and_api_key(request: Request, call_next):
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        unauthorized = False
        if api_key and request.url.path.startswith("/api/v1/") and request.url.path != "/api/v1/health":
            supplied = request.headers.get("X-API-Key", "")
            unauthorized = not hmac.compare_digest(supplied.encode("utf-8"), api_key.encode("utf-8"))
        if unauthorized:
            response = JSONResponse(status_code=401, content={"detail": "A valid API key is required."})
        else:
            response = await call_next(request)

        if request.method in {"POST", "PATCH", "PUT", "DELETE"} and request.url.path.startswith("/api/v1/"):
            audit_connection = None
            try:
                audit_connection = connect_database(db_path)
                status_code = response.status_code
                outcome = "success" if status_code < 400 else "rejected" if status_code < 500 else "error"
                audit_connection.execute(
                    """INSERT INTO audit_log
                       (request_id,occurred_at,method,path,status_code,auth_mode,outcome)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        request_id,
                        _utc_stamp(),
                        request.method,
                        request.url.path[:500],
                        status_code,
                        "api_key_required" if api_key else "api_key_disabled",
                        outcome,
                    ),
                )
                audit_connection.commit()
            except sqlite3.Error:
                logger.exception("Audit log write failed for request_id=%s", request_id)
            finally:
                if audit_connection is not None:
                    audit_connection.close()

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        return response

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/healthz", include_in_schema=False)
    @application.get("/api/v1/health")
    def health() -> dict:
        return {"status": "ok", "service": "irap-api", "version": "1.0.0", "timestamp": _utc_stamp()}

    @application.get("/api/v1/overview")
    def overview(connection: sqlite3.Connection = Depends(_connection)) -> dict:
        summary = reliability_summary(connection)
        recent_readings = connection.execute(
            "SELECT metric,value,unit,measured_at FROM readings ORDER BY measured_at DESC LIMIT 1"
        ).fetchone()
        summary["latest_reading"] = _row_dict(recent_readings) if recent_readings else None
        summary["generated_at"] = _utc_stamp()
        return summary

    @application.get("/api/v1/assets")
    def list_assets(
        q: str = Query(default="", max_length=100),
        site: str | None = Query(default=None, max_length=100),
        status_filter: str | None = Query(default=None, alias="status", pattern="^(operational|maintenance|offline)$"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=50, ge=1, le=200),
        connection: sqlite3.Connection = Depends(_connection),
    ) -> dict:
        clauses: list[str] = []
        parameters: list[object] = []
        if q.strip():
            needle = f"%{q.strip()}%"
            clauses.append("(asset_id LIKE ? OR serial_number LIKE ? OR name LIKE ? OR category LIKE ? OR site LIKE ?)")
            parameters.extend([needle] * 5)
        if site:
            clauses.append("site = ?")
            parameters.append(site)
        if status_filter:
            clauses.append("status = ?")
            parameters.append(status_filter)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        total = connection.execute("SELECT COUNT(*) FROM assets" + where, parameters).fetchone()[0]
        rows = connection.execute("SELECT * FROM assets" + where + " ORDER BY criticality, condition_score LIMIT ? OFFSET ?",
                                  [*parameters, page_size, (page - 1) * page_size]).fetchall()
        return {"items": [_row_dict(row) for row in rows], "page": page, "page_size": page_size,
                "total": total, "pages": (total + page_size - 1) // page_size}

    @application.post("/api/v1/assets", status_code=status.HTTP_201_CREATED)
    def create_asset(payload: AssetCreate, connection: sqlite3.Connection = Depends(_connection)) -> dict:
        asset_id = f"AST-{uuid.uuid4().hex[:8].upper()}"
        now = _utc_stamp()
        installed = _utc_stamp(payload.installed_at)
        next_service = _utc_stamp(payload.next_service_at) if payload.next_service_at else None
        try:
            connection.execute(
                """INSERT INTO assets (asset_id,serial_number,name,category,site,criticality,status,condition_score,
                   installed_at,last_service_at,next_service_at,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (asset_id, payload.serial_number, payload.name, payload.category, payload.site,
                 payload.criticality, payload.status, payload.condition_score, installed, None,
                 next_service, now, now),
            )
            connection.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="An asset with this serial number already exists.") from exc
        row = connection.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        return _row_dict(row)

    @application.get("/api/v1/assets/{asset_id}")
    def get_asset(asset_id: str, connection: sqlite3.Connection = Depends(_connection)) -> dict:
        row = connection.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        return _row_dict(row)

    @application.patch("/api/v1/assets/{asset_id}")
    def update_asset(asset_id: str, payload: AssetUpdate, connection: sqlite3.Connection = Depends(_connection)) -> dict:
        changes = payload.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(status_code=400, detail="Provide at least one field to update.")
        if any(value is None for value in changes.values()):
            raise HTTPException(status_code=422, detail="Updated fields cannot be null.")
        if "next_service_at" in changes:
            changes["next_service_at"] = _utc_stamp(changes["next_service_at"])
        changes["updated_at"] = _utc_stamp()
        assignments = ", ".join(f"{column} = ?" for column in changes)
        cursor = connection.execute(f"UPDATE assets SET {assignments} WHERE asset_id = ?", [*changes.values(), asset_id])
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Asset not found.")
        connection.commit()
        return _row_dict(connection.execute("SELECT * FROM assets WHERE asset_id = ?", (asset_id,)).fetchone())

    @application.get("/api/v1/assets/{asset_id}/readings")
    def asset_readings(asset_id: str, limit: int = Query(default=100, ge=1, le=500),
                       connection: sqlite3.Connection = Depends(_connection)) -> dict:
        if connection.execute("SELECT 1 FROM assets WHERE asset_id = ?", (asset_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        rows = connection.execute("SELECT * FROM readings WHERE asset_id = ? ORDER BY measured_at DESC LIMIT ?",
                                  (asset_id, limit)).fetchall()
        return {"items": [_row_dict(row) for row in rows], "total": len(rows)}

    @application.post("/api/v1/readings", status_code=status.HTTP_201_CREATED)
    def create_reading(payload: ReadingCreate, connection: sqlite3.Connection = Depends(_connection)) -> dict:
        if connection.execute("SELECT 1 FROM assets WHERE asset_id = ?", (payload.asset_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        measured_at = _utc_stamp(payload.measured_at)
        cursor = connection.execute(
            "INSERT INTO readings (asset_id,metric,value,unit,measured_at,source) VALUES (?,?,?,?,?,?)",
            (payload.asset_id, payload.metric, payload.value, UNITS[payload.metric], measured_at, payload.source),
        )
        connection.commit()
        return _row_dict(connection.execute("SELECT * FROM readings WHERE reading_id = ?", (cursor.lastrowid,)).fetchone())


    @application.post("/api/v1/readings/batch", status_code=status.HTTP_201_CREATED)
    def create_reading_batch(
        payload: ReadingBatchCreate,
        response: Response,
        connection: sqlite3.Connection = Depends(_connection),
    ) -> dict:
        """Atomically ingest a bounded telemetry batch with idempotent replay protection."""
        canonical_payload = [item.model_dump(mode="json") for item in payload.readings]
        payload_hash = hashlib.sha256(
            json.dumps(
                canonical_payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT payload_hash,reading_count FROM reading_batches WHERE idempotency_key = ?",
                (payload.idempotency_key,),
            ).fetchone()
            if existing is not None:
                if not hmac.compare_digest(existing["payload_hash"], payload_hash):
                    raise HTTPException(
                        status_code=409,
                        detail="The idempotency key was already used with a different payload.",
                    )
                rows = connection.execute(
                    "SELECT * FROM readings WHERE ingestion_key = ? ORDER BY reading_id",
                    (payload.idempotency_key,),
                ).fetchall()
                connection.rollback()
                response.status_code = status.HTTP_200_OK
                return {
                    "idempotency_key": payload.idempotency_key,
                    "duplicate": True,
                    "count": int(existing["reading_count"]),
                    "items": [_row_dict(row) for row in rows],
                }

            asset_ids = sorted({item.asset_id for item in payload.readings})
            placeholders = ",".join("?" for _ in asset_ids)
            existing_assets = {
                row["asset_id"]
                for row in connection.execute(
                    f"SELECT asset_id FROM assets WHERE asset_id IN ({placeholders})",
                    asset_ids,
                ).fetchall()
            }
            missing_assets = [asset_id for asset_id in asset_ids if asset_id not in existing_assets]
            if missing_assets:
                raise HTTPException(
                    status_code=404,
                    detail={"message": "One or more assets do not exist.", "asset_ids": missing_assets},
                )

            connection.execute(
                """INSERT INTO reading_batches
                   (idempotency_key,payload_hash,created_at,reading_count)
                   VALUES (?,?,?,?)""",
                (payload.idempotency_key, payload_hash, _utc_stamp(), len(payload.readings)),
            )
            for item in payload.readings:
                connection.execute(
                    """INSERT INTO readings
                       (asset_id,metric,value,unit,measured_at,source,ingestion_key)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        item.asset_id,
                        item.metric,
                        item.value,
                        UNITS[item.metric],
                        _utc_stamp(item.measured_at),
                        item.source,
                        payload.idempotency_key,
                    ),
                )
            connection.commit()
        except HTTPException:
            connection.rollback()
            raise
        except sqlite3.Error:
            connection.rollback()
            raise

        rows = connection.execute(
            "SELECT * FROM readings WHERE ingestion_key = ? ORDER BY reading_id",
            (payload.idempotency_key,),
        ).fetchall()
        return {
            "idempotency_key": payload.idempotency_key,
            "duplicate": False,
            "count": len(rows),
            "items": [_row_dict(row) for row in rows],
        }

    @application.get("/api/v1/maintenance")
    def list_maintenance(status_filter: str | None = Query(default=None, alias="status", pattern="^(planned|in_progress|completed|cancelled)$"),
                         limit: int = Query(default=100, ge=1, le=300),
                         connection: sqlite3.Connection = Depends(_connection)) -> dict:
        query = "SELECT m.*,a.name AS asset_name,a.site FROM maintenance m JOIN assets a ON a.asset_id=m.asset_id"
        params: list[object] = []
        if status_filter:
            query += " WHERE m.status = ?"
            params.append(status_filter)
        rows = connection.execute(query + " ORDER BY m.due_at LIMIT ?", [*params, limit]).fetchall()
        return {"items": [_row_dict(row) for row in rows], "total": len(rows)}

    @application.post("/api/v1/maintenance", status_code=status.HTTP_201_CREATED)
    def create_maintenance(payload: MaintenanceCreate, connection: sqlite3.Connection = Depends(_connection)) -> dict:
        if connection.execute("SELECT 1 FROM assets WHERE asset_id = ?", (payload.asset_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        work_id = f"WO-{uuid.uuid4().hex[:8].upper()}"
        connection.execute(
            "INSERT INTO maintenance (work_order_id,asset_id,title,description,priority,status,due_at,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (work_id, payload.asset_id, payload.title, payload.description, payload.priority, "planned", _utc_stamp(payload.due_at), _utc_stamp()),
        )
        connection.commit()
        return _row_dict(connection.execute("SELECT * FROM maintenance WHERE work_order_id = ?", (work_id,)).fetchone())

    @application.patch("/api/v1/maintenance/{work_order_id}")
    def update_maintenance(work_order_id: str, payload: MaintenanceUpdate,
                           connection: sqlite3.Connection = Depends(_connection)) -> dict:
        completed_at = _utc_stamp() if payload.status == "completed" else None
        cursor = connection.execute("UPDATE maintenance SET status=?,completed_at=? WHERE work_order_id=?",
                                    (payload.status, completed_at, work_order_id))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Work order not found.")
        connection.commit()
        return _row_dict(connection.execute("SELECT * FROM maintenance WHERE work_order_id=?", (work_order_id,)).fetchone())

    @application.get("/api/v1/events")
    def list_events(limit: int = Query(default=100, ge=1, le=300),
                    connection: sqlite3.Connection = Depends(_connection)) -> dict:
        rows = connection.execute(
            "SELECT e.*,a.name AS asset_name,a.site FROM failure_events e JOIN assets a ON a.asset_id=e.asset_id ORDER BY e.started_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return {"items": [_row_dict(row) for row in rows], "total": len(rows)}

    @application.post("/api/v1/events", status_code=status.HTTP_201_CREATED)
    def create_event(payload: FailureEventCreate, connection: sqlite3.Connection = Depends(_connection)) -> dict:
        if connection.execute("SELECT 1 FROM assets WHERE asset_id = ?", (payload.asset_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        event_id = f"EVT-{uuid.uuid4().hex[:8].upper()}"
        started_at = _utc_stamp(payload.started_at)
        connection.execute(
            "INSERT INTO failure_events (event_id,asset_id,failure_mode,severity,started_at,ended_at,duration_minutes,status,notes) VALUES (?,?,?,?,?,?,?,?,?)",
            (event_id, payload.asset_id, payload.failure_mode, payload.severity, started_at, None, 0, "open", payload.notes),
        )
        connection.commit()
        row = connection.execute("SELECT * FROM failure_events WHERE event_id = ?", (event_id,)).fetchone()
        return _row_dict(row)

    @application.patch("/api/v1/events/{event_id}")
    def update_event(event_id: str, payload: FailureEventUpdate,
                     connection: sqlite3.Connection = Depends(_connection)) -> dict:
        row = connection.execute("SELECT started_at FROM failure_events WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Failure event not found.")
        if payload.status == "open":
            ended_at, duration = None, 0.0
        else:
            ended = payload.ended_at or datetime.now(timezone.utc)
            started = datetime.fromisoformat(row["started_at"])
            if ended < started:
                raise HTTPException(status_code=422, detail="Event end time cannot be earlier than start time.")
            ended_at = _utc_stamp(ended)
            duration = (ended - started).total_seconds() / 60
        connection.execute("UPDATE failure_events SET status=?,ended_at=?,duration_minutes=? WHERE event_id=?",
                           (payload.status, ended_at, duration, event_id))
        connection.commit()
        return _row_dict(connection.execute("SELECT * FROM failure_events WHERE event_id=?", (event_id,)).fetchone())

    @application.get("/api/v1/analytics/reliability")
    def reliability(days: int = Query(default=30, ge=1, le=365),
                    connection: sqlite3.Connection = Depends(_connection)) -> dict:
        return reliability_summary(connection, days)

    @application.get("/api/v1/analytics/trends")
    def trends(days: int = Query(default=14, ge=1, le=90),
               connection: sqlite3.Connection = Depends(_connection)) -> dict:
        return {"days": days, "items": telemetry_trend(connection, days)}

    @application.get("/api/v1/export/assets.csv")
    def export_assets(connection: sqlite3.Connection = Depends(_connection)) -> StreamingResponse:
        rows = connection.execute("SELECT * FROM assets ORDER BY asset_id").fetchall()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        columns = ["asset_id", "serial_number", "name", "category", "site", "criticality", "status",
                   "condition_score", "installed_at", "last_service_at", "next_service_at"]
        writer.writerow(columns)
        for row in rows:
            writer.writerow([_safe_csv_cell(row[column]) for column in columns])
        return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=irap-assets.csv"})

    @application.exception_handler(sqlite3.Error)
    async def database_error_handler(_: Request, exc: sqlite3.Error):
        logger.error("Database operation failed: %s", exc)
        return JSONResponse(status_code=500, content={"detail": "A database operation failed."})

    return application


app = create_app()
