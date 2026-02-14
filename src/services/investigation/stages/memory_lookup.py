from __future__ import annotations

import time

import structlog

from src.core.exceptions import PipelineAbortError
from src.models.enums import StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class MemoryLookupStage(BaseStage):
    def __init__(self, knowledge_service, trace_builder: TraceBuilder) -> None:
        self._knowledge = knowledge_service
        self._trace = trace_builder

    @property
    def name(self) -> str:
        return "memory_lookup"

    async def should_execute(self, ctx: StageContext) -> bool:
        return True

    async def execute(self, ctx: StageContext) -> StageContext:
        start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        results = await self._knowledge.search_similar(ctx.raw_error, ctx.classification)
        if results and results[0].similarity_score > 0.85:
            top = results[0]
            ctx.root_cause = top.root_cause
            ctx.fix_suggestion = top.fix_applied
            ctx.from_cache = "full"
            trace_builder.add_step(
                stage=StepType.MEMORY_LOOKUP,
                action="Found highly similar past incident with confirmed resolution",
                result={"incident_id": top.incident_id, "similarity": top.similarity_score},
                reasoning=(
                    f"This error matches incident {top.incident_id} with "
                    f"{round(top.similarity_score * 100, 2)}% similarity."
                ),
                was_cached=True,
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            raise PipelineAbortError(message="Resolution found in fix history with high confidence")

        if results:
            ctx.similar_incidents = [item.__dict__ for item in results]
            trace_builder.add_step(
                stage=StepType.MEMORY_LOOKUP,
                action=f"Found {len(results)} similar past incidents for reference",
                result={"count": len(results)},
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        else:
            trace_builder.add_step(
                stage=StepType.MEMORY_LOOKUP,
                action="No similar past incidents found in knowledge base",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
