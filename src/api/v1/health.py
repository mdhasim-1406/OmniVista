from __future__ import annotations

import time
from pathlib import Path

from fastapi import APIRouter, Request

from src.core.database import check_db_health
from src.core.redis import redis_manager
from src.schemas.api import HealthResponse

router = APIRouter(tags=["health"])
APP_START_TIME = time.monotonic()


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    postgres_ok = await check_db_health()
    redis_ok = await redis_manager.health_check()

    chroma_dir = request.app.state.settings.chromadb_persist_dir
    chroma_ok = Path(chroma_dir).exists() or Path(chroma_dir).parent.exists()

    checks = {
        "postgres": "ok" if postgres_ok else "failed",
        "redis": "ok" if redis_ok else "failed",
        "chromadb": "ok" if chroma_ok else "failed",
    }
    all_ok = all(value == "ok" for value in checks.values())

    return HealthResponse(
        status="healthy" if all_ok else "degraded",
        checks=checks,
        version="1.0.0",
        uptime_seconds=round(time.monotonic() - APP_START_TIME, 3),
    )
