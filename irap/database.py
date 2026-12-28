"""SQLite persistence and deterministic demo-data bootstrap for IRAP."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .migrations import apply_migrations

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS assets (
    asset_id TEXT PRIMARY KEY,
    serial_number TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    site TEXT NOT NULL,
    criticality TEXT NOT NULL CHECK (criticality IN ('A','B','C')),
    status TEXT NOT NULL CHECK (status IN ('operational','maintenance','offline')),
    condition_score REAL NOT NULL CHECK (condition_score >= 0 AND condition_score <= 100),
    installed_at TEXT NOT NULL,
    last_service_at TEXT,
    next_service_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assets_status ON assets(status);
CREATE INDEX IF NOT EXISTS idx_assets_site ON assets(site);
CREATE TABLE IF NOT EXISTS readings (
    reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    metric TEXT NOT NULL CHECK (metric IN ('temperature_c','vibration_mm_s','pressure_bar','current_a')),
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    measured_at TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual'
);
CREATE INDEX IF NOT EXISTS idx_readings_asset_time ON readings(asset_id, measured_at DESC);
CREATE INDEX IF NOT EXISTS idx_readings_metric_time ON readings(metric, measured_at DESC);
CREATE TABLE IF NOT EXISTS maintenance (
    work_order_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL CHECK (priority IN ('low','medium','high','critical')),
    status TEXT NOT NULL CHECK (status IN ('planned','in_progress','completed','cancelled')),
    due_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_maintenance_due ON maintenance(status, due_at);
CREATE TABLE IF NOT EXISTS failure_events (
    event_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    failure_mode TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('low','medium','high','critical')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_minutes REAL NOT NULL DEFAULT 0 CHECK (duration_minutes >= 0),
    status TEXT NOT NULL CHECK (status IN ('open','resolved')),
    notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_events_started ON failure_events(started_at DESC);
"""


def connect_database(path: str | Path) -> sqlite3.Connection:
    """Open a short-lived connection with safe SQLite defaults."""
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 15000")
    return connection


def initialize_database(path: str | Path) -> None:
    with closing(connect_database(path)) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)
        connection.commit()
        apply_migrations(connection)


def seed_demo_data(path: str | Path) -> bool:
    """Insert a synthetic fleet only when the database is empty. Never overwrite data."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    stamp = now.isoformat()
    assets = [
        ("AST-1001", "PMP-4401", "Cooling water pump 01", "Pump", "North plant", "A", "operational", 94, 980, 24),
        ("AST-1002", "MTR-2208", "Main drive motor 08", "Motor", "North plant", "A", "operational", 88, 720, 18),
        ("AST-1003", "CMP-1802", "Air compressor 02", "Compressor", "Utilities", "A", "maintenance", 58, 610, 2),
        ("AST-1004", "HXR-3104", "Heat exchanger 04", "Heat exchanger", "Process line 1", "B", "operational", 82, 540, 32),
        ("AST-1005", "FAN-9012", "Induced draft fan 12", "Fan", "Boiler house", "B", "operational", 73, 430, 12),
        ("AST-1006", "PMP-4410", "Feed pump 10", "Pump", "Process line 2", "A", "offline", 36, 320, -3),
        ("AST-1007", "MTR-2216", "Conveyor motor 16", "Motor", "Packaging", "C", "operational", 91, 290, 45),
        ("AST-1008", "CHL-0701", "Chiller unit 01", "Chiller", "Utilities", "A", "operational", 66, 250, 6),
        ("AST-1009", "GBX-5511", "Gearbox 11", "Gearbox", "Packaging", "B", "operational", 79, 190, 21),
        ("AST-1010", "BLR-0020", "Boiler feed assembly", "Boiler", "Boiler house", "A", "operational", 86, 160, 28),
        ("AST-1011", "PMP-4421", "Transfer pump 21", "Pump", "Tank farm", "C", "operational", 62, 140, 8),
        ("AST-1012", "MTR-2224", "Exhaust motor 24", "Motor", "North plant", "B", "operational", 97, 110, 55),
    ]
    with closing(connect_database(path)) as connection:
        if connection.execute("SELECT 1 FROM assets LIMIT 1").fetchone():
            return False
        for item in assets:
            asset_id, serial, name, category, site, criticality, status, score, service_days, due_days = item
            last_service = (now - timedelta(days=service_days)).isoformat()
            next_service = (now + timedelta(days=due_days)).isoformat()
            installed = (now - timedelta(days=service_days + 900)).isoformat()
            connection.execute(
                """INSERT INTO assets (asset_id,serial_number,name,category,site,criticality,status,
                   condition_score,installed_at,last_service_at,next_service_at,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (asset_id, serial, name, category, site, criticality, status, score, installed,
                 last_service, next_service, stamp, stamp),
            )
        metric_specs = {
            "temperature_c": ("°C", 61.0),
            "vibration_mm_s": ("mm/s", 2.1),
            "pressure_bar": ("bar", 7.4),
            "current_a": ("A", 24.0),
        }
        for index, item in enumerate(assets):
            asset_id, _, _, _, _, _, _, score, *_ = item
            for day in range(13, -1, -1):
                point_time = (now - timedelta(days=day, hours=8)).isoformat()
                drift = (100 - score) / 100
                for metric, (unit, baseline) in metric_specs.items():
                    multiplier = {"temperature_c": 13, "vibration_mm_s": 1.8,
                                  "pressure_bar": 1.2, "current_a": 7}[metric]
                    value = baseline + drift * multiplier + ((index + day) % 5 - 2) * 0.08
                    connection.execute(
                        "INSERT INTO readings (asset_id,metric,value,unit,measured_at,source) VALUES (?,?,?,?,?,?)",
                        (asset_id, metric, round(value, 2), unit, point_time, "synthetic-demo"),
                    )
        maintenance_rows = [
            ("WO-2401", "AST-1003", "Compressor bearing inspection", "Inspect bearing temperature and lubrication circuit.", "critical", "in_progress", -1),
            ("WO-2402", "AST-1006", "Feed pump seal replacement", "Replace seal and verify vibration after restart.", "critical", "planned", 1),
            ("WO-2403", "AST-1008", "Chiller coil cleaning", "Clean condenser coil and confirm approach temperature.", "high", "planned", 4),
            ("WO-2404", "AST-1005", "Fan alignment check", "Check coupling alignment and foundation bolts.", "medium", "planned", 9),
            ("WO-2405", "AST-1001", "Pump lubrication route", "Routine lubrication and condition confirmation.", "low", "completed", -5),
        ]
        for work_id, asset_id, title, description, priority, status, due_days in maintenance_rows:
            due = (now + timedelta(days=due_days)).isoformat()
            completed = stamp if status == "completed" else None
            connection.execute(
                """INSERT INTO maintenance (work_order_id,asset_id,title,description,priority,status,due_at,created_at,completed_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (work_id, asset_id, title, description, priority, status, due, stamp, completed),
            )
        event_rows = [
            ("EVT-8101", "AST-1006", "Mechanical seal leakage", "critical", 26, 180, "resolved", "Seal wear detected during inspection."),
            ("EVT-8102", "AST-1003", "High bearing temperature", "high", 8, 95, "resolved", "Lubrication circuit cleaned; verify on next round."),
            ("EVT-8103", "AST-1008", "Refrigerant pressure instability", "medium", 3, 42, "resolved", "Pressure switch reset after leak check."),
            ("EVT-8104", "AST-1005", "Elevated vibration", "medium", 1, 0, "open", "Pending route-based inspection."),
        ]
        for event_id, asset_id, mode, severity, days_ago, duration, status, notes in event_rows:
            started = (now - timedelta(days=days_ago, hours=5)).isoformat()
            ended = (now - timedelta(days=days_ago, hours=5) + timedelta(minutes=duration)).isoformat() if status == "resolved" else None
            connection.execute(
                """INSERT INTO failure_events (event_id,asset_id,failure_mode,severity,started_at,ended_at,
                   duration_minutes,status,notes) VALUES (?,?,?,?,?,?,?,?,?)""",
                (event_id, asset_id, mode, severity, started, ended, duration, status, notes),
            )
        connection.commit()
    return True
