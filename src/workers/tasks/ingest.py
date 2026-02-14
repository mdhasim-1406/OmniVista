from __future__ import annotations

from uuid import UUID


async def run_triage(incident_id: UUID, correlation_id: str, triage_service) -> None:
    await triage_service.triage(incident_id, correlation_id)
