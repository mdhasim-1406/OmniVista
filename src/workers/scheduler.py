from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import structlog

from src.models.enums import InvestigationStatus, IncidentStatus

logger = structlog.get_logger()


class Scheduler:
    def __init__(self, uow_factory) -> None:
        self._uow_factory = uow_factory
        self._running = False

    async def run(self) -> None:
        self._running = True
        while self._running:
            await self._recover_untriaged_incidents()
            await self._fail_stuck_investigations()
            await self._daily_summary()
            await asyncio.sleep(300)

    async def stop(self) -> None:
        self._running = False

    async def _recover_untriaged_incidents(self) -> None:
        async with self._uow_factory() as uow:
            incidents = await uow.incidents.get_open_incidents(skip=0, limit=100)
            logger.info("scheduler_open_incidents", count=len(incidents))

    async def _fail_stuck_investigations(self) -> None:
        threshold = datetime.now(UTC) - timedelta(minutes=30)
        async with self._uow_factory() as uow:
            investigations = await uow.investigations.get_all(skip=0, limit=200)
            for item in investigations:
                if (
                    item.status == InvestigationStatus.RUNNING
                    and item.started_at is not None
                    and item.started_at < threshold
                ):
                    await uow.investigations.update_status(
                        item.id,
                        InvestigationStatus.FAILED,
                        error_message="timed out",
                    )
            await uow.commit()

    async def _daily_summary(self) -> None:
        if datetime.now(UTC).hour != 0:
            return
        async with self._uow_factory() as uow:
            total_open = await uow.incidents.count({"status": IncidentStatus.OPEN})
            metrics = await uow.investigations.get_metrics()
        logger.info("daily_summary", total_open=total_open, metrics=metrics)
