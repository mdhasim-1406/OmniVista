from __future__ import annotations

from redis.asyncio.client import Redis

from src.utils.hashing import hash_prompt


class ResponseCache:
    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def get(self, prompt_hash: str) -> str | None:
        value = await self._redis.get(f"synapse:llm_cache:{prompt_hash}")
        if value is None:
            return None
        return str(value)

    async def set(self, prompt_hash: str, response: str, ttl_seconds: int = 3600) -> None:
        await self._redis.set(f"synapse:llm_cache:{prompt_hash}", response, ex=ttl_seconds)

    def hash_prompt(self, prompt: str, model: str, temperature: float) -> str:
        return hash_prompt(prompt, model, temperature)
