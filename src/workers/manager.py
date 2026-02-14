from __future__ import annotations

import asyncio
import signal
from uuid import UUID

import structlog

from src.core.events import INCIDENT_CREATED, Event
from src.workers.tasks.ingest import run_triage

logger = structlog.get_logger()


class WorkerManager:
    def __init__(self, event_bus, triage_service, investigation_service) -> None:
        self._event_bus = event_bus
        self._triage_service = triage_service
        self._investigation_service = investigation_service
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        self._event_bus.subscribe_local(INCIDENT_CREATED, self._on_incident_created)
        self._event_bus.start_redis_listener()

        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, self._stop_event.set)

        logger.info("worker_started")
        await self._stop_event.wait()
        logger.info("worker_stopped")

    async def _on_incident_created(self, event: Event) -> None:
        incident_id = UUID(event.data["incident_id"])
        correlation_id = event.correlation_id or event.data.get("correlation_id") or str(UUID(int=0))
        await run_triage(incident_id, str(correlation_id), self._triage_service)


async def main() -> None:
    logger.info("worker_manager_entrypoint")


if __name__ == "__main__":
    asyncio.run(main())
