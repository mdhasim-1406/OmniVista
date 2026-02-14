from __future__ import annotations

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, IDMixin, TimestampMixin
from src.models.enums import InvestigationStatus


class Investigation(Base, IDMixin, TimestampMixin):
    __tablename__ = "investigations"

    incident_id: Mapped[object] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    correlation_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    status: Mapped[InvestigationStatus] = mapped_column(
        Enum(InvestigationStatus, name="investigation_status_enum"),
        default=InvestigationStatus.QUEUED,
        nullable=False,
    )
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    fix_suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_cost_cents: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    models_used: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hypothesis_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    commits_analyzed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    similar_incidents_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    from_cache: Mapped[str] = mapped_column(String(10), default="false", nullable=False)
    started_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="investigations")
    trace_steps: Mapped[list["TraceStep"]] = relationship(
        "TraceStep",
        back_populates="investigation",
        cascade="all, delete-orphan",
        order_by="TraceStep.sequence",
    )
    hypotheses: Mapped[list["Hypothesis"]] = relationship(
        "Hypothesis",
        back_populates="investigation",
        cascade="all, delete-orphan",
    )
