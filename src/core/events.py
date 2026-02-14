from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog

from src.core.redis import redis_manager

logger = structlog.get_logger()

INCIDENT_CREATED = "incident.created"
INCIDENT_UPDATED = "incident.updated"
INVESTIGATION_STARTED = "investigation.started"
INVESTIGATION_STAGE_COMPLETED = "investigation.stage_completed"
INVESTIGATION_COMPLETED = "investigation.completed"
INVESTIGATION_FAILED = "investigation.failed"
RESOLUTION_CREATED = "resolution.created"


@dataclass
class Event:
    event_type: str
    data: dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    correlation_id: str | None = None


EventHandler = Callable[[Event], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._listener_task: asyncio.Task[None] | None = None

    def subscribe_local(self, event_type: str, handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    async def emit(self, event: Event) -> None:
        handlers = self._handlers.get(event.event_type, [])
        for handler in handlers:
            await handler(event)

        channel = f"synapse:events:{event.event_type}"
        await redis_manager.publish(channel, asdict(event))

    async def _dispatch(self, event: Event) -> None:
        handlers = self._handlers.get(event.event_type, [])
        for handler in handlers:
            try:
                await handler(event)
            except (RuntimeError, ValueError, TypeError):
                logger.exception("event_handler_failed", event_type=event.event_type)

    async def _listen(self) -> None:
        client = redis_manager.get_client()
        pubsub = client.pubsub()
        await pubsub.psubscribe("synapse:events:*")
        try:
            async for message in pubsub.listen():
                if message.get("type") != "pmessage":
                    continue

                payload = message.get("data")
                if not isinstance(payload, str):
                    continue

                parsed = json.loads(payload)
                event = Event(
                    event_type=parsed["event_type"],
                    data=parsed.get("data", {}),
                    timestamp=parsed.get("timestamp", datetime.now(UTC).isoformat()),
                    correlation_id=parsed.get("correlation_id"),
                )
                await self._dispatch(event)
        finally:
            await pubsub.punsubscribe("synapse:events:*")
            await pubsub.aclose()

    def start_redis_listener(self) -> None:
        if self._listener_task is None or self._listener_task.done():
            self._listener_task = asyncio.create_task(self._listen())


event_bus = EventBus()
