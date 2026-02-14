from __future__ import annotations

from dataclasses import dataclass

import httpx
import structlog

from src.core.exceptions import AuthenticationError, InsufficientBudgetError, OpenRouterError, RateLimitError
from src.integrations.openrouter.client import LLMResponse, OpenRouterClient
from src.integrations.openrouter.models import ModelSpec

logger = structlog.get_logger()


@dataclass
class FallbackFailure:
    model_id: str
    error: str


class FallbackChain:
    def __init__(self, client: OpenRouterClient, models: list[ModelSpec]) -> None:
        self._client = client
        self._models = models

    async def execute(
        self,
        prompt: str,
        temperature: float,
        max_tokens: int,
        system_prompt: str | None,
        correlation_id: str | None,
    ) -> LLMResponse:
        failures: list[FallbackFailure] = []

        for model in self._models:
            try:
                return await self._client.complete(
                    prompt=prompt,
                    model=model.id,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    system_prompt=system_prompt,
                    correlation_id=correlation_id,
                )
            except (RateLimitError, OpenRouterError, httpx.TimeoutException) as exc:
                failures.append(FallbackFailure(model_id=model.id, error=str(exc)))
                logger.warning("fallback_model_failed", model=model.id, error=str(exc))
                continue
            except (AuthenticationError, InsufficientBudgetError):
                raise

        raise OpenRouterError(
            message="All fallback models failed",
            details={"failures": [failure.__dict__ for failure in failures]},
        )
