import sqlite3
from pathlib import Path

from irap.database import initialize_database


def test_initialize_database_applies_and_preserves_schema_version(tmp_path: Path) -> None:
    database = tmp_path / "migration.db"

    initialize_database(database)
    initialize_database(database)

    connection = sqlite3.connect(database)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 2
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(audit_log)").fetchall()
        }
        assert {
            "audit_id",
            "request_id",
            "occurred_at",
            "method",
            "path",
            "status_code",
            "auth_mode",
            "outcome",
        }.issubset(columns)
        reading_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(readings)").fetchall()
        }
        assert "ingestion_key" in reading_columns
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'reading_batches'"
        ).fetchone() is not None
    finally:
        connection.close()


def test_initialize_database_rejects_newer_schema_version(tmp_path: Path) -> None:
    database = tmp_path / "future-schema.db"
    connection = sqlite3.connect(database)
    connection.execute("PRAGMA user_version = 999")
    connection.close()

    try:
        initialize_database(database)
    except RuntimeError as exc:
        assert "newer than supported" in str(exc)
    else:
        raise AssertionError("A future database schema must not be silently downgraded.")
