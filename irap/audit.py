"""Read-only API access to the application request audit trail."""
from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Query, Request


router = APIRouter(tags=["audit"])


def _row_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


@router.get("/api/v1/audit")
def list_audit_events(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Return paginated mutation metadata without request bodies or secrets."""
    connection = sqlite3.connect(request.app.state.database_path, timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        total = int(connection.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0])
        rows = connection.execute(
            """SELECT audit_id,request_id,occurred_at,method,path,status_code,auth_mode,outcome
               FROM audit_log ORDER BY audit_id DESC LIMIT ? OFFSET ?""",
            (page_size, (page - 1) * page_size),
        ).fetchall()
        return {
            "items": [_row_dict(row) for row in rows],
            "page": page,
            "page_size": page_size,
            "total": total,
            "pages": (total + page_size - 1) // page_size,
        }
    finally:
        connection.close()
