from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["ws"])


@router.websocket("/ws/investigations/{investigation_id}")
async def investigation_ws(websocket: WebSocket, investigation_id: UUID) -> None:
    app = websocket.app
    manager = app.state.websocket_manager

    async with app.state.uow_factory() as uow:
        investigation = await uow.investigations.get_by_id(investigation_id)
    if investigation is None:
        await websocket.close(code=4404)
        return

    await manager.connect(websocket, str(investigation_id))
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(websocket, str(investigation_id))
