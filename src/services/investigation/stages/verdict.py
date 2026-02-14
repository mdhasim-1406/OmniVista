from __future__ import annotations

import time

import structlog

from src.models.enums import StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class VerdictStage(BaseStage):
    def __init__(self, llm_orchestrator, trace_builder: TraceBuilder, context_engine) -> None:
        self._llm = llm_orchestrator
        self._trace = trace_builder
        self._context_engine = context_engine

    @property
    def name(self) -> str:
        return "root_cause_synthesis"

    async def should_execute(self, ctx: StageContext) -> bool:
        return True

    async def execute(self, ctx: StageContext) -> StageContext:
        start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        logger.info("verdict_stage_entered", investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None)
        try:
            context_summary = self._context_engine.build_context_summary(
                commits=ctx.commits,
                similar_incidents=ctx.similar_incidents,
                classification=ctx.classification,
                metadata={},
            )

            result, trace = await self._llm.synthesize_verdict(
                raw_error=ctx.raw_error,
                classification=ctx.classification or {},
                verified_hypotheses=ctx.verified_hypotheses,
                context={"summary": context_summary},
                correlation_id=ctx.correlation_id,
            )
            ctx.root_cause = result.root_cause
            ctx.fix_suggestion = result.fix_suggestion
            ctx.confidence = result.confidence
            ctx.total_cost_cents += trace.cost_cents
            ctx.total_tokens += trace.tokens_used
            ctx.models_used.append(trace.model_used)

            trace_builder.add_step(
                stage=StepType.ROOT_CAUSE_SYNTHESIS,
                action="Determined root cause",
                result=result.model_dump(),
                model_used=trace.model_used,
                tokens=trace.tokens_used,
                cost=trace.cost_cents,
                reasoning=result.explanation,
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            return ctx
        except Exception as exc:
            logger.error(
                "stage_fell_back",
                stage=self.name,
                error=str(exc),
                error_type=type(exc).__name__,
                exc_info=True,
            )
            logger.exception(
                "verdict_stage_failed",
                investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
                correlation_id=ctx.correlation_id,
                error=str(exc),
            )
            primary = ctx.verified_hypotheses[0] if ctx.verified_hypotheses else (ctx.hypotheses[0] if ctx.hypotheses else {})
            fallback_root = str(primary.get("title") or "Unable to confirm a single root cause due to upstream model outages")
            fallback_fix = "Validate recent dependency/config changes and retry with stable provider connectivity."
            fallback_confidence = float(primary.get("confidence", 0.45))

            ctx.root_cause = fallback_root
            ctx.fix_suggestion = fallback_fix
            ctx.confidence = max(0.35, min(0.8, fallback_confidence))
            trace_builder.add_step(
                stage=StepType.ROOT_CAUSE_SYNTHESIS,
                action="Generated fallback root-cause verdict",
                result={
                    "root_cause": ctx.root_cause,
                    "fix_suggestion": ctx.fix_suggestion,
                    "confidence": ctx.confidence,
                },
                reasoning="Verdict synthesized from available context and hypothesis data without LLM output.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
