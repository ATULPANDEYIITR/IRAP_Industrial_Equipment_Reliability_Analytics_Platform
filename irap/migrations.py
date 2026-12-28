"""Versioned SQLite schema migrations."""
from __future__ import annotations

import sqlite3

SCHEMA_VERSION = 2


def apply_migrations(connection: sqlite3.Connection) -> None:
    """Bring an existing IRAP database up to the current schema version."""
    current_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
    if current_version > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema version {current_version} is newer than supported "
            f"version {SCHEMA_VERSION}."
        )

    if current_version < 1:
        connection.executescript(
            """
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS audit_log (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                method TEXT NOT NULL CHECK (method IN ('POST','PATCH','PUT','DELETE')),
                path TEXT NOT NULL,
                status_code INTEGER NOT NULL CHECK (status_code BETWEEN 100 AND 599),
                auth_mode TEXT NOT NULL CHECK (auth_mode IN ('api_key_required','api_key_disabled')),
                outcome TEXT NOT NULL CHECK (outcome IN ('success','rejected','error'))
            );
            CREATE INDEX IF NOT EXISTS idx_audit_log_occurred
                ON audit_log(occurred_at DESC);
            PRAGMA user_version = 1;
            COMMIT;
            """
        )
        current_version = 1

    if current_version < 2:
        connection.executescript(
            """
            BEGIN IMMEDIATE;
            ALTER TABLE readings ADD COLUMN ingestion_key TEXT;
            CREATE INDEX IF NOT EXISTS idx_readings_ingestion_key
                ON readings(ingestion_key, reading_id);
            CREATE TABLE IF NOT EXISTS reading_batches (
                idempotency_key TEXT PRIMARY KEY,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                reading_count INTEGER NOT NULL CHECK (reading_count BETWEEN 1 AND 500)
            );
            PRAGMA user_version = 2;
            COMMIT;
            """
        )

    connection.commit()
