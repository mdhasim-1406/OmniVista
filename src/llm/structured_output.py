from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Generic, TypeVar

import structlog
from pydantic import BaseModel, ValidationError

from src.core.exceptions import MaxRetriesExceededError

logger = structlog.get_logger()
T = TypeVar("T", bound=BaseModel)


@dataclass
class ParseMetadata:
    attempts: int = 0
    corrections: list[dict[str, str]] = field(default_factory=list)
    model_used: str = ""
    total_tokens: int = 0
    fell_back: bool = False
    final_strategy: str = ""


class StructuredOutputParser(Generic[T]):
    def __init__(self, llm_client, max_retries: int = 3, fallback_model: str | None = None) -> None:
        self._llm_client = llm_client
        self._max_retries = max_retries
        self._fallback_model = fallback_model

    async def parse(
        self,
        prompt: str,
        system_prompt: str,
        schema: type[T],
        model: str,
        correlation_id: str,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> tuple[T, ParseMetadata]:
        meta = ParseMetadata(model_used=model)
        primary = await self._try_parse_loop(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=schema,
            model=model,
            temperature=temperature,
            correlation_id=correlation_id,
            meta=meta,
            max_tokens=max_tokens,
        )
        if primary is not None:
            return primary, meta

        if self._fallback_model is not None and self._fallback_model != model:
            meta.fell_back = True
            meta.model_used = self._fallback_model
            fallback = await self._try_parse_loop(
                prompt=prompt,
                system_prompt=system_prompt,
                schema=schema,
                model=self._fallback_model,
                temperature=temperature,
                correlation_id=correlation_id,
                meta=meta,
                max_tokens=max_tokens,
            )
            if fallback is not None:
                return fallback, meta

        raise MaxRetriesExceededError(
            message="Structured parsing failed after retries and fallback",
            details={"attempts": meta.attempts, "corrections": meta.corrections},
        )

    async def _try_parse_loop(
        self,
        prompt: str,
        system_prompt: str,
        schema: type[T],
        model: str,
        temperature: float,
        correlation_id: str,
        meta: ParseMetadata,
        max_tokens: int,
    ) -> T | None:
        current_prompt = prompt
        for attempt in range(1, self._max_retries + 1):
            response = await self._llm_client.complete(
                prompt=current_prompt,
                system_prompt=system_prompt,
                model=model,
                temperature=temperature,
                correlation_id=correlation_id,
                max_tokens=max_tokens,
            )
            meta.attempts += 1
            meta.total_tokens += response.total_tokens
            extracted = self._try_extract_and_validate(response.content, schema)
            if extracted is not None:
                parsed, strategy = extracted
                meta.final_strategy = strategy
                meta.model_used = response.model_used
                return parsed

            errors = self._get_validation_errors(response.content, schema)
            meta.corrections.append(
                {
                    "attempt": str(attempt),
                    "error": errors,
                    "raw": response.content[:2000],
                }
            )
            current_prompt = (
                "Your previous response did not match the required JSON schema.\n"
                f"Validation errors:\n{errors}\n\n"
                f"Previous response:\n{response.content[:2000]}\n\n"
                "Return corrected JSON only."
            )
            logger.warning("structured_output_retry", attempt=attempt, error=errors)

        return None

    def _try_extract_and_validate(self, raw: str, schema: type[T]) -> tuple[T, str] | None:
        text = raw.strip()

        strategies: list[tuple[str, str]] = [("direct", text)]

        block_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if block_match is not None:
            strategies.append(("code_block", block_match.group(1).strip()))

        brace = self._extract_brace_json(text)
        if brace is not None:
            strategies.append(("brace_extraction", brace))

        repaired = self._repair_json_candidate(text)
        if repaired is not None:
            strategies.append(("partial_repair", repaired))

        for name, candidate in strategies:
            try:
                parsed = schema.model_validate_json(candidate)
                return parsed, name
            except (ValidationError, json.JSONDecodeError, ValueError):
                continue
        return None

    def _extract_brace_json(self, raw: str) -> str | None:
        start = raw.find("{")
        if start == -1:
            return None
        depth = 0
        for index in range(start, len(raw)):
            char = raw[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return raw[start : index + 1]
        return None

    def _repair_json_candidate(self, raw: str) -> str | None:
        candidate = raw.strip()
        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
        open_braces = candidate.count("{")
        close_braces = candidate.count("}")
        if open_braces > close_braces:
            candidate += "}" * (open_braces - close_braces)
        open_brackets = candidate.count("[")
        close_brackets = candidate.count("]")
        if open_brackets > close_brackets:
            candidate += "]" * (open_brackets - close_brackets)
        return candidate

    def _get_validation_errors(self, raw: str, schema: type[T]) -> str:
        try:
            parsed_json = json.loads(raw)
        except json.JSONDecodeError as exc:
            return f"Invalid JSON: {exc}"

        try:
            schema.model_validate(parsed_json)
            return "Unknown validation issue"
        except ValidationError as exc:
            return str(exc)
