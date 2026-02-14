from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, IDMixin, TimestampMixin
from src.models.enums import StepType


class TraceStep(Base, IDMixin, TimestampMixin):
    __tablename__ = "trace_steps"

    investigation_id: Mapped[object] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("investigations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[StepType] = mapped_column(Enum(StepType, name="step_type_enum"), nullable=False)
    action: Mapped[str] = mapped_column(String(200), nullable=False)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_cents: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    was_cached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    self_correction_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    investigation: Mapped["Investigation"] = relationship("Investigation", back_populates="trace_steps")
