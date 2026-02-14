from __future__ import annotations

from uuid import UUID


async def index_resolution(resolution_id: UUID, uow_factory, knowledge_service) -> None:
    async with uow_factory() as uow:
        resolution = await uow.resolutions.get_by_id(resolution_id)
        if resolution is None:
            return
        incident = await uow.incidents.get_by_id(resolution.incident_id)
        if incident is None:
            return
        await knowledge_service.store_resolution(
            incident_id=incident.id,
            raw_error=incident.raw_error,
            root_cause=resolution.root_cause,
            fix_applied=resolution.fix_applied,
            classification=incident.parsed_error or {},
        )
        await uow.resolutions.mark_indexed(resolution.id)
        await uow.commit()
