from __future__ import annotations

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, IDMixin, TimestampMixin


class CommitContext(Base, IDMixin, TimestampMixin):
    __tablename__ = "commit_contexts"

    investigation_id: Mapped[object | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("investigations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    repo: Mapped[str] = mapped_column(String(500), nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    author: Mapped[str | None] = mapped_column(String(200), nullable=True)
    message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    committed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    files_changed: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list, nullable=False)
    diff_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_dependency_change: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_config_change: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_diff: Mapped[str | None] = mapped_column(Text, nullable=True)
