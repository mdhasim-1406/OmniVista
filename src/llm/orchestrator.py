from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import structlog

from src.core.exceptions import OpenRouterError, StructuredOutputError
from src.integrations.openrouter.client import OpenRouterClient
from src.integrations.openrouter.cost_tracker import CostTracker
from src.integrations.openrouter.fallback_chain import FallbackChain
from src.integrations.openrouter.models import ModelSpec
from src.integrations.openrouter.router import ModelRouter
from src.llm.prompt_builder import PromptBuilder
from src.llm.structured_output import StructuredOutputParser
from src.models.enums import Severity, TaskType
from src.schemas.llm import ClassificationResult, HypothesisList, RootCauseVerdict, VerificationResult

logger = structlog.get_logger()


@dataclass
class TraceData:
    model_used: str
    tokens_used: int
    cost_cents: float
    latency_ms: int
    attempts: int
    fell_back: bool


class LLMOrchestrator:
    def __init__(self, client: OpenRouterClient, router: ModelRouter, cost_tracker: CostTracker) -> None:
        self._client = client
        self._router = router
        self._cost_tracker = cost_tracker

    async def classify(self, raw_error: str, correlation_id: str) -> tuple[ClassificationResult, TraceData]:
        model = self._router.select(TaskType.CLASSIFICATION)
        system_prompt, prompt = PromptBuilder.build_classification_prompt(raw_error)
        parser = StructuredOutputParser[ClassificationResult](
            llm_client=self._client,
            max_retries=3,
            fallback_model=self._router.get_fallback_chain(model)[0].id,
        )

        result, meta = await parser.parse(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=ClassificationResult,
            model=model.id,
            correlation_id=correlation_id,
            max_tokens=400,
        )
        cost_cents = self._router.record_spend(model, meta.total_tokens // 2, meta.total_tokens // 2)
        await self._cost_tracker.record(
            investigation_id=UUID(int=0),
            model_id=meta.model_used,
            input_tokens=meta.total_tokens // 2,
            output_tokens=meta.total_tokens // 2,
            cost_cents=cost_cents,
        )
        return result, TraceData(meta.model_used, meta.total_tokens, cost_cents, 0, meta.attempts, meta.fell_back)

    async def generate_hypotheses(
        self,
        raw_error: str,
        classification: dict[str, object],
        commits: list[dict[str, object]],
        similar_fixes: list[dict[str, object]],
        severity: Severity,
        correlation_id: str,
    ) -> tuple[HypothesisList, TraceData]:
        model = self._router.select(TaskType.HYPOTHESIS_GENERATION, severity=severity)
        system_prompt, prompt = PromptBuilder.build_hypothesis_prompt(
            raw_error=raw_error,
            classification=classification,
            commits=commits,
            similar_fixes=similar_fixes,
        )
        return await self._parse_with_fallback(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=HypothesisList,
            model=model,
            correlation_id=correlation_id,
            max_tokens=900,
        )

    async def verify_hypothesis(
        self,
        hypothesis: dict[str, object],
        commit_diff: str,
        raw_error: str,
        severity: Severity,
        correlation_id: str,
    ) -> tuple[VerificationResult, TraceData]:
        model = self._router.select(TaskType.HYPOTHESIS_VERIFICATION, severity=severity)
        system_prompt, prompt = PromptBuilder.build_verification_prompt(
            hypothesis=hypothesis,
            commit_diff=commit_diff,
            error=raw_error,
        )
        return await self._parse_with_fallback(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=VerificationResult,
            model=model,
            correlation_id=correlation_id,
            max_tokens=450,
        )

    async def synthesize_verdict(
        self,
        raw_error: str,
        classification: dict[str, object],
        verified_hypotheses: list[dict[str, object]],
        context: dict[str, object],
        correlation_id: str,
    ) -> tuple[RootCauseVerdict, TraceData]:
        model = self._router.select(TaskType.ROOT_CAUSE_SYNTHESIS)
        system_prompt, prompt = PromptBuilder.build_verdict_prompt(
            error=raw_error,
            classification=classification,
            verified_hypotheses=verified_hypotheses,
            context=context,
        )
        return await self._parse_with_fallback(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=RootCauseVerdict,
            model=model,
            correlation_id=correlation_id,
            max_tokens=700,
        )

    async def _parse_with_fallback(
        self,
        prompt,
        system_prompt,
        schema,
        model: ModelSpec,
        correlation_id: str,
        max_tokens: int = 1024,
    ):
        try:
            parser = StructuredOutputParser(
                llm_client=self._client,
                max_retries=3,
                fallback_model=self._router.get_fallback_chain(model)[0].id,
            )
            result, meta = await parser.parse(
                prompt=prompt,
                system_prompt=system_prompt,
                schema=schema,
                model=model.id,
                correlation_id=correlation_id,
                max_tokens=max_tokens,
            )
        except OpenRouterError:
            logger.warning("llm_primary_failed_using_fallback_chain", model=model.id)
            fallback_models = self._router.get_fallback_chain(model)
            fallback_chain = FallbackChain(self._client, fallback_models)
            response = await fallback_chain.execute(
                prompt=prompt,
                temperature=0.1,
                max_tokens=max_tokens,
                system_prompt=system_prompt,
                correlation_id=correlation_id,
            )
            parser = StructuredOutputParser(llm_client=self._client, max_retries=1, fallback_model=None)
            parsed = parser._try_extract_and_validate(response.content, schema)
            if parsed is None:
                raise StructuredOutputError(message="Fallback response could not be parsed")
            result, strategy = parsed
            meta = type("Meta", (), {"model_used": response.model_used, "total_tokens": response.total_tokens, "attempts": 1, "fell_back": True, "final_strategy": strategy})
        except StructuredOutputError:
            logger.exception("structured_output_failure", correlation_id=correlation_id)
            raise

        cost_cents = self._router.record_spend(model, meta.total_tokens // 2, meta.total_tokens // 2)
        trace = TraceData(
            model_used=meta.model_used,
            tokens_used=meta.total_tokens,
            cost_cents=cost_cents,
            latency_ms=0,
            attempts=meta.attempts,
            fell_back=meta.fell_back,
        )
        return result, trace
