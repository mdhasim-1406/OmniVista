from __future__ import annotations

import time

import structlog

from src.models.enums import StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class LearnStage(BaseStage):
    def __init__(self, knowledge_service, trace_builder: TraceBuilder) -> None:
        self._knowledge = knowledge_service
        self._trace = trace_builder

    @property
    def name(self) -> str:
        return "learning"

    async def should_execute(self, ctx: StageContext) -> bool:
        return True

    async def execute(self, ctx: StageContext) -> StageContext:
        start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        if not (ctx.root_cause and (ctx.confidence or 0.0) >= 0.3):
            trace_builder.add_step(
                stage=StepType.LEARNING,
                action="Learning skipped due to low-confidence or missing verdict",
                reasoning="Knowledge index is updated only when confidence is above threshold.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            return ctx

        try:
            await self._knowledge.store_resolution(
                incident_id=ctx.incident_id,
                raw_error=ctx.raw_error,
                root_cause=ctx.root_cause or "",
                fix_applied=ctx.fix_suggestion or "",
                classification=ctx.classification or {},
            )
            trace_builder.add_step(
                stage=StepType.LEARNING,
                action="Indexed findings in knowledge base for future reference",
                reasoning="Stored with embedding. Future similar errors will benefit from this analysis.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        except Exception as exc:
            logger.error(
                "stage_fell_back",
                stage=self.name,
                error=str(exc),
                error_type=type(exc).__name__,
                exc_info=True,
            )
            logger.exception(
                "learning_stage_index_failed",
                investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
                correlation_id=ctx.correlation_id,
                error=str(exc),
            )
            trace_builder.add_step(
                stage=StepType.LEARNING,
                action="Learning degraded: indexing failed",
                result={"error": str(exc)[:200]},
                reasoning="Investigation results remain persisted even when indexing is unavailable.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
