"""API request models and validation rules."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Metric = Literal["temperature_c", "vibration_mm_s", "pressure_bar", "current_a"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AssetCreate(StrictModel):
    serial_number: str = Field(min_length=2, max_length=48, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=64)
    site: str = Field(min_length=2, max_length=100)
    criticality: Literal["A", "B", "C"] = "B"
    status: Literal["operational", "maintenance", "offline"] = "operational"
    condition_score: float = Field(ge=0, le=100)
    installed_at: datetime | None = None
    next_service_at: datetime | None = None

    @field_validator("installed_at", "next_service_at")
    @classmethod
    def normalize_optional_dates(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class AssetUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    site: str | None = Field(default=None, min_length=2, max_length=100)
    criticality: Literal["A", "B", "C"] | None = None
    status: Literal["operational", "maintenance", "offline"] | None = None
    condition_score: float | None = Field(default=None, ge=0, le=100)
    next_service_at: datetime | None = None

    @field_validator("next_service_at")
    @classmethod
    def normalize_service_date(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class ReadingCreate(StrictModel):
    asset_id: str = Field(min_length=3, max_length=32)
    metric: Metric
    value: float = Field(allow_inf_nan=False, ge=0, le=1_000_000)
    measured_at: datetime | None = None
    source: str = Field(default="manual", min_length=2, max_length=64)

    @field_validator("measured_at")
    @classmethod
    def normalize_date(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class MaintenanceCreate(StrictModel):
    asset_id: str = Field(min_length=3, max_length=32)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=1000)
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    due_at: datetime

    @field_validator("due_at")
    @classmethod
    def normalize_due_date(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class MaintenanceUpdate(StrictModel):
    status: Literal["planned", "in_progress", "completed", "cancelled"]


class FailureEventCreate(StrictModel):
    asset_id: str = Field(min_length=3, max_length=32)
    failure_mode: str = Field(min_length=3, max_length=120)
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    started_at: datetime | None = None
    notes: str = Field(default="", max_length=1000)

    @field_validator("started_at")
    @classmethod
    def normalize_start_date(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class FailureEventUpdate(StrictModel):
    status: Literal["open", "resolved"]
    ended_at: datetime | None = None

    @field_validator("ended_at")
    @classmethod
    def normalize_end_date(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class ReadingBatchCreate(StrictModel):
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    )
    readings: list[ReadingCreate] = Field(min_length=1, max_length=500)
