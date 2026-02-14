from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from enum import Enum
from typing import Awaitable, Callable, TypeVar

import structlog

from src.core.exceptions import CircuitOpenError

logger = structlog.get_logger()
T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    reset_timeout: float = 30.0

    def __post_init__(self) -> None:
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_at: float | None = None
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitState:
        return self._state

    async def call(self, func: Callable[[], Awaitable[T]]) -> T:
        async with self._lock:
            await self._ensure_state()
            if self._state == CircuitState.OPEN:
                raise CircuitOpenError(
                    message="Circuit is open",
                    details={"failure_threshold": self.failure_threshold},
                )

        try:
            result = await func()
        except Exception:
            async with self._lock:
                await self._record_failure()
            raise

        async with self._lock:
            await self._record_success()
        return result

    async def _ensure_state(self) -> None:
        if self._state != CircuitState.OPEN or self._last_failure_at is None:
            return
        elapsed = time.monotonic() - self._last_failure_at
        if elapsed >= self.reset_timeout:
            self._state = CircuitState.HALF_OPEN
            logger.info("circuit_transition", state=self._state.value)

    async def _record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_at = time.monotonic()

        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.OPEN
            logger.warning("circuit_transition", state=self._state.value)
            return

        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
            logger.warning("circuit_transition", state=self._state.value)

    async def _record_success(self) -> None:
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED
            logger.info("circuit_transition", state=self._state.value)
        self._failure_count = 0
        self._last_failure_at = None
