from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import selectinload

from src.models.enums import InvestigationStatus
from src.models.investigation import Investigation
from src.repositories.base import BaseRepository


class InvestigationRepository(BaseRepository[Investigation]):
    def __init__(self, session) -> None:
        super().__init__(session=session, model=Investigation)

    async def get_with_traces(self, investigation_id: UUID) -> Investigation | None:
        stmt = (
            select(Investigation)
            .where(Investigation.id == investigation_id)
            .options(
                selectinload(Investigation.trace_steps),
                selectinload(Investigation.hypotheses),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_for_incident(self, incident_id: UUID) -> Investigation | None:
        stmt = (
            select(Investigation)
            .where(Investigation.incident_id == incident_id)
            .order_by(desc(Investigation.created_at))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_for_incident(self, incident_id: UUID) -> Investigation | None:
        stmt = (
            select(Investigation)
            .where(
                Investigation.incident_id == incident_id,
                Investigation.status.in_([InvestigationStatus.QUEUED, InvestigationStatus.RUNNING]),
            )
            .order_by(desc(Investigation.created_at))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_correlation_id(self, correlation_id: str) -> Investigation | None:
        stmt = select(Investigation).where(Investigation.correlation_id == correlation_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_status(
        self,
        investigation_id: UUID,
        status: InvestigationStatus,
        error_message: str | None = None,
    ) -> Investigation | None:
        investigation = await self.get_by_id(investigation_id)
        if investigation is None:
            return None

        investigation.status = status
        investigation.error_message = error_message
        if status in {
            InvestigationStatus.COMPLETED,
            InvestigationStatus.FAILED,
            InvestigationStatus.ABORTED,
        }:
            investigation.completed_at = datetime.now(UTC)

        await self.session.flush()
        await self.session.refresh(investigation)
        return investigation

    async def claim_queued_for_run(self, investigation_id: UUID) -> bool:
        stmt = (
            update(Investigation)
            .where(
                Investigation.id == investigation_id,
                Investigation.status == InvestigationStatus.QUEUED,
            )
            .values(status=InvestigationStatus.RUNNING, started_at=datetime.now(UTC))
        )
        result = await self.session.execute(stmt)
        return bool(result.rowcount)

    async def get_metrics(self) -> dict[str, object]:
        total_stmt = select(func.count()).select_from(Investigation)
        avg_duration_stmt = select(func.avg(Investigation.duration_ms))
        total_cost_stmt = select(func.coalesce(func.sum(Investigation.total_cost_cents), 0.0))
        by_status_stmt = (
            select(Investigation.status, func.count())
            .group_by(Investigation.status)
            .select_from(Investigation)
        )

        total = int((await self.session.execute(total_stmt)).scalar_one())
        avg_duration = float((await self.session.execute(avg_duration_stmt)).scalar_one() or 0.0)
        total_cost = float((await self.session.execute(total_cost_stmt)).scalar_one() or 0.0)
        rows = (await self.session.execute(by_status_stmt)).all()

        return {
            "total_investigations": total,
            "avg_investigation_duration_ms": avg_duration,
            "total_cost_cents": total_cost,
            "investigations_by_status": {status.value: int(count) for status, count in rows},
        }
