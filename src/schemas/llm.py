from __future__ import annotations

from pydantic import BaseModel, Field

from src.models.enums import Severity


class ClassificationResult(BaseModel):
    severity: Severity
    category: str
    language: str
    framework: str | None
    error_type: str
    one_line_summary: str = Field(max_length=100)


class EvidenceItem(BaseModel):
    type: str
    reference: str
    relevance: str


class HypothesisItem(BaseModel):
    rank: int = Field(ge=1, le=3)
    title: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[EvidenceItem]
    affected_files: list[str]
    reasoning: str


class HypothesisList(BaseModel):
    hypotheses: list[HypothesisItem]


class VerificationResult(BaseModel):
    hypothesis_rank: int
    status: str
    reasoning: str
    additional_evidence: list[EvidenceItem]


class RootCauseVerdict(BaseModel):
    root_cause: str
    explanation: str
    fix_suggestion: str
    confidence: float = Field(ge=0.0, le=1.0)
    contributing_factors: list[str]
    prevention_advice: str
