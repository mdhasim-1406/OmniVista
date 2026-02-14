from __future__ import annotations

from uuid import UUID


class NotificationService:
    def __init__(self, websocket_manager) -> None:
        self._websocket_manager = websocket_manager

    async def notify_investigation_update(
        self,
        investigation_id: UUID,
        event_type: str,
        data: dict,
    ) -> None:
        await self._websocket_manager.send_to_investigation(
            investigation_id=str(investigation_id),
            message={"type": event_type, "data": data},
        )

    async def notify_new_incident(self, incident) -> None:
        await self._websocket_manager.broadcast(
            {"type": "incident_created", "data": {"incident_id": str(incident.id), "title": incident.title}}
        )
