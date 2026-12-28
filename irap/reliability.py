"""Window-aware reliability calculations for industrial failure events."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Iterable, Mapping, Any


def _as_utc(value: str | datetime) -> datetime:
    """Parse an ISO timestamp and normalize it to UTC."""
    moment = datetime.fromisoformat(value) if isinstance(value, str) else value
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _event_value(event: Mapping[str, Any], key: str, default: Any = None) -> Any:
    """Read a mapping field or sqlite3.Row column without assuming dict.get()."""
    try:
        return event[key]
    except (KeyError, IndexError, TypeError):
        return default


def _merged_minutes(intervals: list[tuple[datetime, datetime]]) -> float:
    """Return the union length of intervals, avoiding double-counted downtime."""
    if not intervals:
        return 0.0
    intervals.sort(key=lambda pair: pair[0])
    total = 0.0
    active_start, active_end = intervals[0]
    for start, end in intervals[1:]:
        if start <= active_end:
            active_end = max(active_end, end)
            continue
        total += (active_end - active_start).total_seconds() / 60
        active_start, active_end = start, end
    total += (active_end - active_start).total_seconds() / 60
    return max(0.0, total)


def calculate_failure_metrics(
    events: Iterable[Mapping[str, Any]],
    window_start: datetime,
    window_end: datetime,
) -> dict[str, float | int | None]:
    """Calculate failure count, clipped fleet downtime, and resolved MTTR.

    Failure count is based on incident start time. Downtime is the union of each
    asset's incident intervals clipped to the observation window, so incidents
    crossing either boundary are handled and overlapping incidents on one asset
    are not double-counted. MTTR averages full durations for incidents resolved
    inside the observation window.
    """
    start_bound = _as_utc(window_start)
    end_bound = _as_utc(window_end)
    if end_bound <= start_bound:
        raise ValueError("window_end must be later than window_start")

    intervals_by_asset: dict[str, list[tuple[datetime, datetime]]] = defaultdict(list)
    failures = 0
    resolved_durations: list[float] = []

    for event in events:
        started_at = _as_utc(event["started_at"])
        status = str(event["status"])
        ended_value = _event_value(event, "ended_at")

        if start_bound <= started_at <= end_bound:
            failures += 1

        if status == "open":
            actual_end = end_bound
        elif ended_value:
            actual_end = _as_utc(ended_value)
        else:
            stored_minutes = max(0.0, float(_event_value(event, "duration_minutes") or 0.0))
            actual_end = started_at + timedelta(minutes=stored_minutes)

        if actual_end < started_at:
            actual_end = started_at

        clipped_start = max(started_at, start_bound)
        clipped_end = min(actual_end, end_bound)
        if clipped_end > clipped_start:
            asset_id = str(_event_value(event, "asset_id") or "__unknown_asset__")
            intervals_by_asset[asset_id].append((clipped_start, clipped_end))

        if status == "resolved" and start_bound <= actual_end <= end_bound:
            resolved_durations.append(max(0.0, (actual_end - started_at).total_seconds() / 60))

    downtime_minutes = sum(_merged_minutes(intervals) for intervals in intervals_by_asset.values())
    mttr_minutes = sum(resolved_durations) / len(resolved_durations) if resolved_durations else None
    return {
        "failures": failures,
        "downtime_minutes": downtime_minutes,
        "mttr_minutes": mttr_minutes,
        "resolved_in_window": len(resolved_durations),
    }
