from __future__ import annotations

from collections.abc import Callable
from typing import ParamSpec, TypeVar

import structlog
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

logger = structlog.get_logger()
P = ParamSpec("P")
T = TypeVar("T")


def _before_sleep_log(state: RetryCallState) -> None:
    if state.outcome is None or state.outcome.exception() is None:
        return
    logger.warning(
        "retrying_operation",
        attempt=state.attempt_number,
        exception=str(state.outcome.exception()),
    )


def retry_with_backoff(
    max_retries: int = 3,
    initial_wait: int = 1,
    max_wait: int = 30,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    return Retrying(
        stop=stop_after_attempt(max_retries),
        wait=wait_exponential_jitter(initial=initial_wait, max=max_wait),
        retry=retry_if_exception_type(retryable_exceptions),
        reraise=True,
        before_sleep=_before_sleep_log,
    ).wraps


def async_retry_with_backoff(
    max_retries: int = 3,
    initial_wait: int = 1,
    max_wait: int = 30,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    return AsyncRetrying(
        stop=stop_after_attempt(max_retries),
        wait=wait_exponential_jitter(initial=initial_wait, max=max_wait),
        retry=retry_if_exception_type(retryable_exceptions),
        reraise=True,
        before_sleep=_before_sleep_log,
    ).wraps
