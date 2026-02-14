from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.models.enums import IncidentStatus, LogSource, Severity


class IncidentCreate(BaseModel):
    raw_error: str = Field(min_length=10)
    source: LogSource = LogSource.API
    repo_url: str | None = None
    branch: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    fingerprint: str
    title: str
    raw_error: str
    parsed_error: dict[str, object] | None
    source: LogSource
    severity: Severity | None
    status: IncidentStatus
    language: str | None
    framework: str | None
    repo_url: str | None
    branch: str | None
    occurrence_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    metadata_: dict[str, object]
    created_at: datetime
    updated_at: datetime
    investigation_count: int = 0
    latest_investigation_status: str | None = None


class IncidentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    severity: Severity | None
    status: IncidentStatus
    occurrence_count: int
    last_seen_at: datetime


class IncidentListResponse(BaseModel):
    incidents: list[IncidentResponse]
    total: int
    page: int
    page_size: int
