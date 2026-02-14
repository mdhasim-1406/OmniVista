from __future__ import annotations

import time

import structlog

from src.models.enums import Severity, StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class HypothesizeStage(BaseStage):
    def __init__(self, llm_orchestrator, trace_builder: TraceBuilder) -> None:
        self._llm = llm_orchestrator
        self._trace = trace_builder

    @property
    def name(self) -> str:
        return "hypothesis_generation"

    async def should_execute(self, ctx: StageContext) -> bool:
        return True

    async def execute(self, ctx: StageContext) -> StageContext:
        start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        logger.info("hypothesize_stage_entered", investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None)
        try:
            result, trace = await self._llm.generate_hypotheses(
                raw_error=ctx.raw_error,
                classification=ctx.classification or {},
                commits=ctx.commits or [],
                similar_fixes=ctx.similar_incidents,
                severity=ctx.severity or Severity.MEDIUM,
                correlation_id=ctx.correlation_id,
            )
            ctx.hypotheses = [item.model_dump() for item in result.hypotheses]
            ctx.total_cost_cents += trace.cost_cents
            ctx.total_tokens += trace.tokens_used
            ctx.models_used.append(trace.model_used)

            trace_builder.add_step(
                stage=StepType.HYPOTHESIS_GENERATION,
                action=f"Generated {len(ctx.hypotheses)} hypotheses",
                result={
                    "count": len(ctx.hypotheses),
                    "hypotheses": [
                        {
                            "rank": hypothesis.get("rank"),
                            "title": hypothesis.get("title"),
                            "confidence": hypothesis.get("confidence"),
                        }
                        for hypothesis in ctx.hypotheses
                    ],
                },
                model_used=trace.model_used,
                tokens=trace.tokens_used,
                cost=trace.cost_cents,
                reasoning="Generated candidate root-cause hypotheses in a single model call.",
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
                "hypothesize_stage_failed",
                investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
                correlation_id=ctx.correlation_id,
                error=str(exc),
            )
            fallback_hypotheses = [
                {
                    "rank": 1,
                    "title": "Unable to generate AI hypotheses — manual investigation recommended",
                    "description": "The LLM hypothesis stage failed; proceed with manual root-cause analysis using collected context.",
                    "confidence": 0.0,
                    "evidence": [{"type": "system", "reference": "llm_failure", "relevance": "high"}],
                    "affected_files": [],
                    "reasoning": "Fallback hypothesis created after hypothesis generation failure.",
                },
            ]
            ctx.hypotheses = fallback_hypotheses
            trace_builder.add_step(
                stage=StepType.HYPOTHESIS_GENERATION,
                action=f"Generated {len(fallback_hypotheses)} fallback hypothesis",
                result={"count": len(fallback_hypotheses), "hypotheses": fallback_hypotheses},
                reasoning="Fallback hypothesis created after hypothesis generation failure.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
