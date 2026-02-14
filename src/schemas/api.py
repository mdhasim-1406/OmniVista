from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    checks: dict[str, str]
    version: str
    uptime_seconds: float


class ErrorResponse(BaseModel):
    error: dict[str, object | None]


class MetricsResponse(BaseModel):
    total_incidents: int
    total_investigations: int
    total_cost_cents: float
    avg_investigation_duration_ms: float
    model_usage: dict[str, int]
    cache_hit_rate: float
    investigations_by_status: dict[str, int]
