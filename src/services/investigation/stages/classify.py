from __future__ import annotations

import re
import time

import structlog

from src.models.enums import Severity
from src.models.enums import StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class ClassifyStage(BaseStage):
    def __init__(self, llm_orchestrator, trace_builder: TraceBuilder) -> None:
        self._llm = llm_orchestrator
        self._trace = trace_builder

    @property
    def name(self) -> str:
        return "classification"

    async def should_execute(self, ctx: StageContext) -> bool:
        return ctx.classification is None

    async def execute(self, ctx: StageContext) -> StageContext:
        start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        try:
            result, trace = await self._llm.classify(ctx.raw_error, ctx.correlation_id)
            ctx.classification = result.model_dump()
            ctx.severity = result.severity
            ctx.total_cost_cents += trace.cost_cents
            ctx.total_tokens += trace.tokens_used
            ctx.models_used.append(trace.model_used)

            trace_builder.add_step(
                stage=StepType.CLASSIFICATION,
                action="Classified error severity and category",
                result=result.model_dump(),
                model_used=trace.model_used,
                tokens=trace.tokens_used,
                cost=trace.cost_cents,
                reasoning="Classification inferred from error semantics and severity rubric.",
                self_correction_attempts=max(0, trace.attempts - 1),
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            return ctx
        except Exception as e:
            logger.error(
                "stage_fell_back",
                stage=self.name,
                error=str(e),
                error_type=type(e).__name__,
                exc_info=True,
            )
            lowered = ctx.raw_error.lower()
            if "memoryerror" in lowered or "out of memory" in lowered:
                severity = Severity.CRITICAL
                category = "memory_error"
            elif re.search(r"timeout|timed out|connection", lowered):
                severity = Severity.HIGH
                category = "connectivity_error"
            elif "valueerror" in lowered or "typeerror" in lowered:
                severity = Severity.MEDIUM
                category = "application_error"
            else:
                severity = Severity.MEDIUM
                category = "unknown"

            fallback_result = {
                "severity": severity,
                "category": category,
                "language": "python" if "traceback" in lowered else "unknown",
                "framework": None,
                "error_type": ctx.raw_error.split(":")[-1].strip()[:80],
                "one_line_summary": "Fallback classification used due to provider unavailability"[:100],
            }
            ctx.classification = fallback_result
            ctx.severity = severity
            trace_builder.add_step(
                stage=StepType.CLASSIFICATION,
                action="Classified error with heuristic fallback",
                result={
                    **fallback_result,
                    "severity": severity.value,
                },
                reasoning="LLM classification unavailable; deterministic error-pattern rules applied.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
