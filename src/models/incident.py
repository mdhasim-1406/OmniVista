from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Enum, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, IDMixin, TimestampMixin
from src.models.enums import IncidentStatus, LogSource, Severity


class Incident(Base, IDMixin, TimestampMixin):
    __tablename__ = "incidents"

    fingerprint: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    raw_error: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_error: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    source: Mapped[LogSource] = mapped_column(Enum(LogSource, name="log_source_enum"), nullable=False)
    severity: Mapped[Severity | None] = mapped_column(Enum(Severity, name="severity_enum"), nullable=True)
    status: Mapped[IncidentStatus] = mapped_column(
        Enum(IncidentStatus, name="incident_status_enum"),
        default=IncidentStatus.OPEN,
        nullable=False,
    )
    language: Mapped[str | None] = mapped_column(String(50), nullable=True)
    framework: Mapped[str | None] = mapped_column(String(100), nullable=True)
    repo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    branch: Mapped[str | None] = mapped_column(String(200), nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, nullable=False)

    investigations: Mapped[list["Investigation"]] = relationship(
        "Investigation",
        back_populates="incident",
        cascade="all, delete-orphan",
    )
    resolutions: Mapped[list["Resolution"]] = relationship(
        "Resolution",
        back_populates="incident",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_incidents_fingerprint", "fingerprint"),
        Index("ix_incidents_severity", "severity"),
        Index("ix_incidents_status", "status"),
        Index("ix_incidents_created_at_desc", "created_at"),
        Index("ix_incidents_status_severity", "status", "severity"),
    )
