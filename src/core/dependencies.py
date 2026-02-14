from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Header, HTTPException, status
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import Settings, get_settings as get_cached_settings
from src.core.database import get_db_session
from src.core.events import EventBus, event_bus
from src.core.redis import redis_manager


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with get_db_session() as session:
        yield session


def get_redis() -> Redis:
    return redis_manager.get_client()


def get_settings() -> Settings:
    return get_cached_settings()


async def get_unit_of_work() -> AsyncGenerator[object, None]:
    from src.repositories.unit_of_work import UnitOfWork

    uow = UnitOfWork()
    async with uow:
        yield uow


def get_event_bus() -> EventBus:
    return event_bus


def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    settings = get_cached_settings()
    if settings.api_key is None:
        return

    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
