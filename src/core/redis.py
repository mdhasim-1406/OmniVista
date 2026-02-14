from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import redis.asyncio as redis
from redis.asyncio.client import PubSub, Redis

from src.core.config import get_settings


class RedisManager:
    def __init__(self) -> None:
        self._client: Redis | None = None

    async def connect(self) -> None:
        settings = get_settings()
        self._client = redis.from_url(settings.redis_url, decode_responses=True)

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def get_client(self) -> Redis:
        if self._client is None:
            msg = "Redis client is not connected"
            raise RuntimeError(msg)
        return self._client

    async def health_check(self) -> bool:
        if self._client is None:
            return False
        pong = await self._client.ping()
        return bool(pong)

    async def publish(self, channel: str, message: dict[str, Any]) -> int:
        if self._client is None:
            return 0
        payload = json.dumps(message)
        return await self._client.publish(channel, payload)

    async def subscribe(self, channel: str) -> AsyncIterator[dict[str, Any]]:
        if self._client is None:
            msg = "Redis client is not connected"
            raise RuntimeError(msg)
        pubsub: PubSub = self._client.pubsub()
        await pubsub.subscribe(channel)
        try:
            async for raw in pubsub.listen():
                if raw.get("type") != "message":
                    continue
                data = raw.get("data")
                if not isinstance(data, str):
                    continue
                yield json.loads(data)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()


redis_manager = RedisManager()
