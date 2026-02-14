from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.models.enums import InvestigationStatus, StepType


class TraceStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    investigation_id: UUID
    sequence: int
    stage: StepType
    action: str
    input_summary: str | None
    result_summary: str | None
    result_data: dict[str, object] | None
    model_used: str | None
    tokens_used: int
    cost_cents: float
    reasoning: str | None
    duration_ms: int | None
    was_cached: bool
    self_correction_attempts: int
    created_at: datetime
    updated_at: datetime


class HypothesisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    investigation_id: UUID
    rank: int
    title: str
    description: str
    confidence: float
    evidence: list[dict[str, object]]
    affected_files: list[str]
    verification_status: str
    verification_reasoning: str | None
    created_at: datetime
    updated_at: datetime


class InvestigationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    status: InvestigationStatus
    confidence: float | None
    total_cost_cents: float
    duration_ms: int | None
    from_cache: str


class InvestigationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    correlation_id: str
    status: InvestigationStatus
    root_cause: str | None
    fix_suggestion: str | None
    confidence: float | None
    total_cost_cents: float
    total_tokens: int
    models_used: list[str]
    duration_ms: int | None
    hypothesis_count: int
    commits_analyzed: int
    similar_incidents_found: int
    from_cache: str
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    trace_steps: list[TraceStepResponse]
    hypotheses: list[HypothesisResponse]
