from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx
import structlog

from src.core.exceptions import (
    InsufficientBudgetError,
    ModelNotAvailableError,
    OpenRouterError,
    RateLimitError,
)
from src.utils.circuit_breaker import CircuitBreaker

logger = structlog.get_logger()


@dataclass
class LLMResponse:
    content: str
    model_used: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    latency_ms: int


class OpenRouterClient:
    def __init__(self, api_key: str, base_url: str, timeout: int = 60) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            timeout=timeout,
        )
        self._breaker = CircuitBreaker()

    @property
    def circuit_state(self) -> str:
        return self._breaker.state.value

    async def complete(
        self,
        prompt: str,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        system_prompt: str | None = None,
        correlation_id: str | None = None,
    ) -> LLMResponse:
        messages: list[dict[str, str]] = []
        if system_prompt is not None:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        started = time.perf_counter()

        async def _request() -> httpx.Response:
            return await self._client.post("/chat/completions", json=payload)

        try:
            response = await self._breaker.call(_request)
        except Exception as exc:
            logger.error(
                "openrouter_transport_error",
                model=model,
                error=str(exc),
                error_type=type(exc).__name__,
                correlation_id=correlation_id,
                exc_info=True,
            )
            raise
        latency_ms = int((time.perf_counter() - started) * 1000)

        if response.status_code >= 400:
            logger.error(
                "openrouter_http_error",
                model=model,
                status_code=response.status_code,
                response_body=response.text[:1000],
                correlation_id=correlation_id,
            )

        if response.status_code == 429:
            raise RateLimitError(
                message="OpenRouter rate limit exceeded",
                details={"retry_after": response.headers.get("retry-after")},
            )
        if response.status_code == 402:
            raise InsufficientBudgetError(message="OpenRouter credit/payment limit reached")
        if response.status_code in {502, 503}:
            raise ModelNotAvailableError(message="Model currently unavailable")
        if response.status_code >= 400:
            raise OpenRouterError(
                message="OpenRouter request failed",
                details={"status_code": response.status_code, "body": response.text[:1000]},
            )

        data = response.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        input_tokens = int(usage.get("prompt_tokens", 0))
        output_tokens = int(usage.get("completion_tokens", 0))
        total_tokens = int(usage.get("total_tokens", input_tokens + output_tokens))
        model_used = str(data.get("model", model))

        logger.info(
            "openrouter_call",
            model=model_used,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            correlation_id=correlation_id,
        )

        return LLMResponse(
            content=content,
            model_used=model_used,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
        )

    async def close(self) -> None:
        await self._client.aclose()
