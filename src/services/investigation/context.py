from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from uuid import UUID

from src.models.enums import Severity

if TYPE_CHECKING:
    from src.services.investigation.trace_builder import TraceBuilder


@dataclass
class StageContext:
    incident_id: UUID
    investigation_id: UUID | None
    raw_error: str
    repo_url: str | None
    branch: str | None
    correlation_id: str
    classification: dict[str, object] | None = None
    severity: Severity | None = None
    commits: list[dict[str, object]] = field(default_factory=list)
    similar_incidents: list[dict[str, object]] = field(default_factory=list)
    hypotheses: list[dict[str, object]] = field(default_factory=list)
    verified_hypotheses: list[dict[str, object]] = field(default_factory=list)
    root_cause: str | None = None
    fix_suggestion: str | None = None
    confidence: float | None = None
    from_cache: str = "false"
    trace_steps: list[dict[str, object]] = field(default_factory=list)
    total_cost_cents: float = 0.0
    total_tokens: int = 0
    models_used: list[str] = field(default_factory=list)
    trace_builder: TraceBuilder | None = None
