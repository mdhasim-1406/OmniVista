from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, IDMixin, TimestampMixin


class Resolution(Base, IDMixin, TimestampMixin):
    __tablename__ = "resolutions"

    incident_id: Mapped[object] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    investigation_id: Mapped[object | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("investigations.id", ondelete="SET NULL"),
        nullable=True,
    )
    root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    fix_applied: Mapped[str] = mapped_column(Text, nullable=False)
    fix_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    was_ai_correct: Mapped[str | None] = mapped_column(String(10), nullable=True)
    human_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    indexed_in_vector_store: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="resolutions")
