from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID

from redis.asyncio.client import Redis


class CostTracker:
    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def record(
        self,
        investigation_id: UUID,
        model_id: str,
        input_tokens: int,
        output_tokens: int,
        cost_cents: float,
    ) -> None:
        now = datetime.now(UTC)
        month_key = f"synapse:costs:{now.year}:{now.month:02d}"
        log_key = "synapse:costs:log"

        await self._redis.hincrbyfloat(month_key, "total_cost_cents", cost_cents)
        await self._redis.hincrby(month_key, f"calls:{model_id}", 1)
        await self._redis.hincrbyfloat(month_key, f"cost:{model_id}", cost_cents)
        await self._redis.hincrby(month_key, f"tokens_in:{model_id}", input_tokens)
        await self._redis.hincrby(month_key, f"tokens_out:{model_id}", output_tokens)

        await self._redis.rpush(
            log_key,
            json.dumps(
                {
                    "investigation_id": str(investigation_id),
                    "model_id": model_id,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost_cents": cost_cents,
                    "timestamp": now.isoformat(),
                }
            ),
        )

    async def get_monthly_spend(self) -> float:
        now = datetime.now(UTC)
        month_key = f"synapse:costs:{now.year}:{now.month:02d}"
        value = await self._redis.hget(month_key, "total_cost_cents")
        return float(value or 0.0)

    async def get_investigation_cost(self, investigation_id: UUID) -> float:
        log_key = "synapse:costs:log"
        entries = await self._redis.lrange(log_key, 0, -1)
        total = 0.0
        for entry in entries:
            try:
                parsed = json.loads(entry)
            except json.JSONDecodeError:
                continue
            if parsed.get("investigation_id") != str(investigation_id):
                continue
            total += float(parsed.get("cost_cents", 0.0))
        return total

    async def get_model_usage(self) -> dict[str, dict[str, float | int]]:
        now = datetime.now(UTC)
        month_key = f"synapse:costs:{now.year}:{now.month:02d}"
        data = await self._redis.hgetall(month_key)
        result: dict[str, dict[str, float | int]] = {}
        for key, value in data.items():
            if not key.startswith("calls:"):
                continue
            model_id = key.split(":", 1)[1]
            result[model_id] = {
                "calls": int(value),
                "cost_cents": float(data.get(f"cost:{model_id}", 0.0)),
            }
        return result
