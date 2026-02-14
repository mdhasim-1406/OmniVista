import asyncio

import pytest

from src.core.exceptions import CircuitOpenError
from src.utils.circuit_breaker import CircuitBreaker, CircuitState


@pytest.mark.asyncio
async def test_circuit_opens_after_failures():
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout=1)

    async def bad():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    assert breaker.state == CircuitState.OPEN


@pytest.mark.asyncio
async def test_call_fails_fast_when_circuit_is_open():
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout=10)

    async def bad():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    with pytest.raises(CircuitOpenError):
        await breaker.call(bad)


@pytest.mark.asyncio
async def test_half_open_success_closes_circuit():
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout=0.01)

    async def bad():
        raise RuntimeError("boom")

    async def good():
        return "ok"

    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    await asyncio.sleep(0.02)
    result = await breaker.call(good)
    assert result == "ok"
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.asyncio
async def test_half_open_failure_reopens_circuit():
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout=0.01)

    async def bad():
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    await asyncio.sleep(0.02)
    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    assert breaker.state == CircuitState.OPEN


@pytest.mark.asyncio
async def test_success_resets_failure_count_behavior():
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout=1)

    async def bad():
        raise RuntimeError("boom")

    async def good():
        return True

    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    await breaker.call(good)
    with pytest.raises(RuntimeError):
        await breaker.call(bad)
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.asyncio
async def test_concurrent_failures_eventually_open_circuit():
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout=1)

    async def bad():
        raise RuntimeError("boom")

    await asyncio.gather(
        breaker.call(bad),
        breaker.call(bad),
        return_exceptions=True,
    )
    assert breaker.state == CircuitState.OPEN
