from __future__ import annotations

from collections import defaultdict

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self) -> None:
        self.connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, investigation_id: str) -> None:
        await websocket.accept()
        self.connections[investigation_id].add(websocket)

    async def disconnect(self, websocket: WebSocket, investigation_id: str) -> None:
        if investigation_id in self.connections:
            self.connections[investigation_id].discard(websocket)
            if not self.connections[investigation_id]:
                self.connections.pop(investigation_id, None)

    async def send_to_investigation(self, investigation_id: str, message: dict) -> None:
        sockets = list(self.connections.get(investigation_id, set()))
        for socket in sockets:
            await socket.send_json(message)

    async def broadcast(self, message: dict) -> None:
        for sockets in self.connections.values():
            for socket in list(sockets):
                await socket.send_json(message)
