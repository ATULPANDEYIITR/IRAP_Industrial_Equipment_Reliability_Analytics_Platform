import sqlite3
from pathlib import Path

from irap.database import initialize_database, seed_demo_data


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



def test_existing_version_one_database_upgrades_without_losing_readings(tmp_path: Path) -> None:
    database = tmp_path / "version-one.db"
    initialize_database(database)
    assert seed_demo_data(database)

    connection = sqlite3.connect(database)
    try:
        before = connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
        assert before > 0
        connection.execute("DROP INDEX idx_readings_ingestion_key")
        connection.execute("DROP TABLE reading_batches")
        connection.execute("ALTER TABLE readings DROP COLUMN ingestion_key")
        connection.execute("PRAGMA user_version = 1")
        connection.commit()
    finally:
        connection.close()

    initialize_database(database)

    connection = sqlite3.connect(database)
    try:
        after = connection.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
        assert after == before
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 2
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'index' AND name = 'idx_readings_ingestion_key'"
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'reading_batches'"
        ).fetchone()[0] == 1
    finally:
        connection.close()
