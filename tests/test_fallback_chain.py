import pytest

from src.core.exceptions import AuthenticationError, OpenRouterError
from src.integrations.openrouter.fallback_chain import FallbackChain
from src.integrations.openrouter.models import ModelSpec


class MockClient:
    def __init__(self):
        self.calls = 0

    async def complete(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            raise OpenRouterError(message="failed")
        return type("Resp", (), {"content": "{}", "model_used": kwargs["model"], "total_tokens": 1})


class AlwaysSuccessClient:
    async def complete(self, **kwargs):
        return type("Resp", (), {"content": "{}", "model_used": kwargs["model"], "total_tokens": 1})


class AllFailClient:
    async def complete(self, **kwargs):
        raise OpenRouterError(message="failed")


class AuthFailClient:
    async def complete(self, **kwargs):
        raise AuthenticationError(message="bad auth")


@pytest.mark.asyncio
async def test_fallback_uses_second_model():
    chain = FallbackChain(
        MockClient(),
        [
            ModelSpec("m1", "m1", 0, 0, 1, False, 1, 1, "fast"),
            ModelSpec("m2", "m2", 0, 0, 1, False, 1, 1, "fast"),
        ],
    )
    result = await chain.execute("x", 0.1, 10, None, "cid")
    assert result.model_used == "m2"


@pytest.mark.asyncio
async def test_fallback_returns_first_model_when_successful():
    chain = FallbackChain(
        AlwaysSuccessClient(),
        [ModelSpec("m1", "m1", 0, 0, 1, False, 1, 1, "fast")],
    )
    result = await chain.execute("x", 0.1, 10, None, "cid")
    assert result.model_used == "m1"


@pytest.mark.asyncio
async def test_fallback_raises_when_all_models_fail():
    chain = FallbackChain(
        AllFailClient(),
        [
            ModelSpec("m1", "m1", 0, 0, 1, False, 1, 1, "fast"),
            ModelSpec("m2", "m2", 0, 0, 1, False, 1, 1, "fast"),
        ],
    )
    with pytest.raises(OpenRouterError):
        await chain.execute("x", 0.1, 10, None, "cid")


@pytest.mark.asyncio
async def test_authentication_error_is_not_retried():
    chain = FallbackChain(
        AuthFailClient(),
        [
            ModelSpec("m1", "m1", 0, 0, 1, False, 1, 1, "fast"),
            ModelSpec("m2", "m2", 0, 0, 1, False, 1, 1, "fast"),
        ],
    )
    with pytest.raises(AuthenticationError):
        await chain.execute("x", 0.1, 10, None, "cid")
