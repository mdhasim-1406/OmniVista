from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import case, desc, func, or_, select
from sqlalchemy.orm import selectinload

from src.models.enums import IncidentStatus, Severity
from src.models.incident import Incident
from src.repositories.base import BaseRepository


class IncidentRepository(BaseRepository[Incident]):
    def __init__(self, session) -> None:
        super().__init__(session=session, model=Incident)

    async def get_by_fingerprint(self, fingerprint: str) -> Incident | None:
        stmt = select(Incident).where(Incident.fingerprint == fingerprint)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def increment_occurrence(self, incident_id: UUID) -> Incident:
        incident = await self.get_by_id(incident_id)
        if incident is None:
            msg = f"Incident {incident_id} not found"
            raise ValueError(msg)

        incident.occurrence_count += 1
        incident.last_seen_at = datetime.now(UTC)
        await self.session.flush()
        await self.session.refresh(incident)
        return incident

    async def get_with_investigations(self, incident_id: UUID) -> Incident | None:
        stmt = (
            select(Incident)
            .where(Incident.id == incident_id)
            .options(selectinload(Incident.investigations))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_open_incidents(self, skip: int, limit: int) -> list[Incident]:
        severity_order = case(
            (Incident.severity == Severity.CRITICAL, 1),
            (Incident.severity == Severity.HIGH, 2),
            (Incident.severity == Severity.MEDIUM, 3),
            else_=4,
        )
        stmt = (
            select(Incident)
            .where(Incident.status.in_([IncidentStatus.OPEN, IncidentStatus.INVESTIGATING]))
            .order_by(severity_order, desc(Incident.last_seen_at))
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def search(
        self,
        query: str,
        severity: Severity | None,
        status: IncidentStatus | None,
        skip: int,
        limit: int,
    ) -> tuple[list[Incident], int]:
        stmt = select(Incident)
        count_stmt = select(func.count()).select_from(Incident)

        if query:
            filter_clause = or_(
                Incident.title.ilike(f"%{query}%"),
                Incident.raw_error.ilike(f"%{query}%"),
            )
            stmt = stmt.where(filter_clause)
            count_stmt = count_stmt.where(filter_clause)

        if severity is not None:
            stmt = stmt.where(Incident.severity == severity)
            count_stmt = count_stmt.where(Incident.severity == severity)

        if status is not None:
            stmt = stmt.where(Incident.status == status)
            count_stmt = count_stmt.where(Incident.status == status)

        stmt = stmt.order_by(desc(Incident.last_seen_at)).offset(skip).limit(limit)
        rows = await self.session.execute(stmt)
        total_rows = await self.session.execute(count_stmt)
        return list(rows.scalars().all()), int(total_rows.scalar_one())
