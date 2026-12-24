"""Reliability calculations used by dashboard and reporting endpoints."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sqlite3


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def reliability_summary(connection: sqlite3.Connection, days: int = 30) -> dict:
    """Return availability, MTBF and MTTR using the selected observation window."""
    cutoff = (utc_now() - timedelta(days=days)).isoformat()
    assets = connection.execute("SELECT * FROM assets ORDER BY asset_id").fetchall()
    events = connection.execute(
        "SELECT * FROM failure_events WHERE started_at >= ? ORDER BY started_at DESC", (cutoff,)
    ).fetchall()
    work_orders = connection.execute(
        "SELECT status,due_at FROM maintenance WHERE status IN ('planned','in_progress')"
    ).fetchall()

    downtime_minutes = 0.0
    completed_durations: list[float] = []
    now = utc_now()
    for event in events:
        duration = float(event["duration_minutes"] or 0)
        if event["status"] == "open":
            try:
                started = datetime.fromisoformat(event["started_at"])
                duration = max(duration, (now - started).total_seconds() / 60)
            except ValueError:
                pass
        downtime_minutes += max(0.0, duration)
        if event["status"] == "resolved":
            completed_durations.append(max(0.0, duration))

    fleet_hours = len(assets) * days * 24
    downtime_hours = downtime_minutes / 60
    availability = 100.0 if fleet_hours == 0 else max(0.0, (fleet_hours - downtime_hours) / fleet_hours * 100)
    failures = len(events)
    mtbf = max(0.0, fleet_hours - downtime_hours) / failures if failures else None
    mttr = sum(completed_durations) / len(completed_durations) / 60 if completed_durations else None
    open_orders = [row for row in work_orders if row["status"] != "completed"]
    today = now.isoformat()
    overdue = sum(1 for row in open_orders if row["due_at"] < today)

    health = {"healthy": 0, "watch": 0, "critical": 0}
    status_counts = {"operational": 0, "maintenance": 0, "offline": 0}
    critical_assets = []
    for asset in assets:
        score = float(asset["condition_score"])
        band = "healthy" if score >= 80 else "watch" if score >= 60 else "critical"
        health[band] += 1
        status_counts[asset["status"]] += 1
        if band == "critical" or (asset["criticality"] == "A" and band == "watch"):
            critical_assets.append({"asset_id": asset["asset_id"], "name": asset["name"],
                                    "site": asset["site"], "condition_score": score,
                                    "criticality": asset["criticality"], "status": asset["status"]})
    critical_assets.sort(key=lambda item: (item["condition_score"], item["criticality"]))

    return {
        "window_days": days,
        "assets_total": len(assets),
        "availability_pct": round(availability, 2),
        "mtbf_hours": round(mtbf, 1) if mtbf is not None else None,
        "mttr_hours": round(mttr, 2) if mttr is not None else None,
        "failures": failures,
        "downtime_hours": round(downtime_hours, 2),
        "health": health,
        "status": status_counts,
        "maintenance_open": len(open_orders),
        "maintenance_overdue": overdue,
        "critical_assets": critical_assets[:6],
    }


def telemetry_trend(connection: sqlite3.Connection, days: int = 14) -> list[dict]:
    cutoff = (utc_now() - timedelta(days=days)).isoformat()
    rows = connection.execute(
        """SELECT substr(measured_at,1,10) AS day, metric, AVG(value) AS average, COUNT(*) AS samples
           FROM readings WHERE measured_at >= ? GROUP BY day, metric ORDER BY day, metric""",
        (cutoff,),
    ).fetchall()
    return [{"date": row["day"], "metric": row["metric"], "average": round(row["average"], 3),
             "samples": row["samples"]} for row in rows]
