from __future__ import annotations

import asyncio
import time

from redis.asyncio.client import Redis


class OpenRouterRateLimiter:
    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def acquire(self, model_id: str) -> bool:
        now_ms = int(time.time() * 1000)
        window_seconds = 60
        max_calls = 60

        key = f"synapse:openrouter:rate:{model_id}"
        cutoff = now_ms - (window_seconds * 1000)

        pipe = self._redis.pipeline(transaction=True)
        pipe.zremrangebyscore(key, 0, cutoff)
        pipe.zadd(key, {str(now_ms): now_ms})
        pipe.zcard(key)
        pipe.expire(key, window_seconds)
        results = await pipe.execute()
        return int(results[2]) <= max_calls

    async def wait_and_acquire(self, model_id: str, timeout: float = 30.0) -> bool:
        start = time.perf_counter()
        while time.perf_counter() - start < timeout:
            if await self.acquire(model_id):
                return True
            await asyncio.sleep(0.25)
        return False
