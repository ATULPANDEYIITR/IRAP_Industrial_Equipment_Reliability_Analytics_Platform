from pathlib import Path

from irap.analytics import reliability_summary, telemetry_trend
from irap.database import connect_database, initialize_database


def test_reliability_summary_handles_empty_fleet(tmp_path: Path) -> None:
    database = tmp_path / "empty-analytics.db"
    initialize_database(database)
    connection = connect_database(database)
    try:
        result = reliability_summary(connection, days=30)
        assert result["assets_total"] == 0
        assert result["availability_pct"] == 100
        assert result["mtbf_hours"] is None
        assert result["mttr_hours"] is None
        assert result["critical_assets"] == []
    finally:
        connection.close()


def test_trend_returns_empty_collection_when_no_samples(tmp_path: Path) -> None:
    database = tmp_path / "empty-trend.db"
    initialize_database(database)
    connection = connect_database(database)
    try:
        assert telemetry_trend(connection, days=7) == []
    finally:
        connection.close()
