from __future__ import annotations

import time

from fastapi import Depends, HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from src.core.redis import redis_manager


def _client_key(request: Request) -> str:
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return f"api_key:{api_key}"
    host = request.client.host if request.client else "unknown"
    return f"ip:{host}"


async def _is_allowed(request: Request, limit: int, window_seconds: int) -> tuple[bool, int]:
    client = redis_manager.get_client()
    key = _client_key(request)
    now_ms = int(time.time() * 1000)
    window_start_ms = now_ms - (window_seconds * 1000)
    redis_key = f"synapse:rate_limit:{key}:{request.url.path}"

    pipe = client.pipeline(transaction=True)
    pipe.zremrangebyscore(redis_key, 0, window_start_ms)
    pipe.zadd(redis_key, {str(now_ms): now_ms})
    pipe.zcard(redis_key)
    pipe.expire(redis_key, window_seconds)
    results = await pipe.execute()
    count = int(results[2])

    remaining = max(0, limit - count)
    return count <= limit, remaining


def rate_limit(limit: int, window_seconds: int):
    async def dependency(request: Request) -> None:
        allowed, _ = await _is_allowed(request, limit, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
                headers={"Retry-After": str(window_seconds)},
            )

    return Depends(dependency)


class RateLimiterMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: object) -> Response:
        if request.url.path.startswith("/health"):
            return await call_next(request)

        limit = 100
        window = 60
        if request.method == "POST" and request.url.path == "/api/v1/incidents":
            limit = 10

        try:
            allowed, _ = await _is_allowed(request, limit, window)
        except RuntimeError:
            # Simplest safe behavior: allow traffic if Redis is unavailable for rate limiting.
            return await call_next(request)

        if not allowed:
            return Response(status_code=429, headers={"Retry-After": str(window)})

        return await call_next(request)
