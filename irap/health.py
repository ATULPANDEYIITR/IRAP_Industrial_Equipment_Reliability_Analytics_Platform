"""Liveness and database readiness endpoints."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, HTTPException, Request

from .database import connect_database


router = APIRouter(tags=["health"])


@router.get("/readyz", include_in_schema=False)
@router.get("/api/v1/health/ready")
def readiness(request: Request) -> dict[str, object]:
    """Report ready only when the configured SQLite database can answer a query."""
    connection = None
    try:
        connection = connect_database(request.app.state.database_path)
        connection.execute("SELECT 1").fetchone()
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Database readiness check failed.") from exc
    finally:
        if connection is not None:
            connection.close()
    return {"status": "ready", "checks": {"database": "ok"}}
