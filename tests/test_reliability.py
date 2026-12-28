from datetime import datetime, timezone

import pytest

from irap.reliability import calculate_failure_metrics


UTC = timezone.utc


def dt(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def test_downtime_is_clipped_for_incident_crossing_window_start() -> None:
    result = calculate_failure_metrics(
        [{
            "asset_id": "AST-1",
            "started_at": "2026-01-01T00:00:00+00:00",
            "ended_at": "2026-01-03T00:00:00+00:00",
            "duration_minutes": 2880,
            "status": "resolved",
        }],
        dt("2026-01-02T00:00:00"),
        dt("2026-01-31T00:00:00"),
    )
    assert result["failures"] == 0
    assert result["downtime_minutes"] == 1440
    assert result["mttr_minutes"] == 2880


def test_open_incident_started_before_window_contributes_elapsed_downtime() -> None:
    result = calculate_failure_metrics(
        [{
            "asset_id": "AST-1",
            "started_at": "2025-12-30T00:00:00+00:00",
            "ended_at": None,
            "duration_minutes": 0,
            "status": "open",
        }],
        dt("2026-01-01T00:00:00"),
        dt("2026-01-31T00:00:00"),
    )
    assert result["failures"] == 0
    assert result["downtime_minutes"] == 30 * 24 * 60
    assert result["mttr_minutes"] is None


def test_overlapping_incidents_on_one_asset_are_not_double_counted() -> None:
    result = calculate_failure_metrics(
        [
            {
                "asset_id": "AST-1",
                "started_at": "2026-01-05T00:00:00+00:00",
                "ended_at": "2026-01-06T00:00:00+00:00",
                "duration_minutes": 1440,
                "status": "resolved",
            },
            {
                "asset_id": "AST-1",
                "started_at": "2026-01-05T12:00:00+00:00",
                "ended_at": "2026-01-06T12:00:00+00:00",
                "duration_minutes": 1440,
                "status": "resolved",
            },
        ],
        dt("2026-01-01T00:00:00"),
        dt("2026-01-31T00:00:00"),
    )
    assert result["failures"] == 2
    assert result["downtime_minutes"] == 36 * 60
    assert result["mttr_minutes"] == 24 * 60


def test_rejects_invalid_observation_window() -> None:
    with pytest.raises(ValueError, match="window_end"):
        calculate_failure_metrics([], dt("2026-01-02T00:00:00"), dt("2026-01-01T00:00:00"))


def test_accepts_sqlite_row_records() -> None:
    import sqlite3

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            """SELECT 'AST-ROW' AS asset_id,
                      '2026-01-05T00:00:00+00:00' AS started_at,
                      '2026-01-05T01:00:00+00:00' AS ended_at,
                      60.0 AS duration_minutes,
                      'resolved' AS status"""
        ).fetchone()
        result = calculate_failure_metrics(
            [row],
            dt("2026-01-01T00:00:00"),
            dt("2026-01-31T00:00:00"),
        )
        assert result["failures"] == 1
        assert result["downtime_minutes"] == 60
        assert result["mttr_minutes"] == 60
    finally:
        connection.close()
