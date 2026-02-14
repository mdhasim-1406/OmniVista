from __future__ import annotations

from uuid import UUID

import structlog

logger = structlog.get_logger()


async def run_investigation(
    incident_id: UUID,
    correlation_id: str,
    investigation_service,
    investigation_id: UUID | None = None,
) -> None:
    try:
        await investigation_service.investigate(
            incident_id,
            correlation_id,
            investigation_id=investigation_id,
        )
    except Exception as exc:
        logger.exception(
            "worker_investigation_failed",
            incident_id=str(incident_id),
            investigation_id=str(investigation_id) if investigation_id else None,
            correlation_id=correlation_id,
            error=str(exc),
        )
        if investigation_id is not None:
            await investigation_service.mark_investigation_failed(
                investigation_id,
                f"worker_task: {exc}",
            )
