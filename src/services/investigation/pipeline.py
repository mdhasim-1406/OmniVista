from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Callable

import structlog

from src.core.events import Event, INVESTIGATION_STAGE_COMPLETED
from src.core.exceptions import PipelineAbortError, PipelineStageError
from src.models.enums import InvestigationStatus
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class InvestigationPipeline:
    def __init__(
        self,
        stages: list[BaseStage],
        event_bus,
        trace_builder,
        uow_factory=None,
        stage_timeout_seconds: float = 120.0,
        trace_builder_factory: Callable[[], TraceBuilder] | None = None,
    ) -> None:
        self._stages = stages
        self._event_bus = event_bus
        self._trace_builder = trace_builder
        self._trace_builder_factory = trace_builder_factory
        self._uow_factory = uow_factory
        self._stage_timeout_seconds = stage_timeout_seconds

    async def run(self, ctx: StageContext) -> StageContext:
        logger.info(
            "PIPELINE_TASK_ENTERED",
            investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
            incident_id=str(ctx.incident_id) if ctx.incident_id else None,
            correlation_id=ctx.correlation_id,
        )
        trace_builder = self._trace_builder_factory() if self._trace_builder_factory else self._trace_builder
        trace_builder.reset()
        ctx.trace_builder = trace_builder
        for stage in self._stages:
            try:
                should_execute = await asyncio.wait_for(
                    stage.should_execute(ctx),
                    timeout=self._stage_timeout_seconds,
                )
                if not should_execute:
                    logger.info("pipeline_stage_skipped", stage=stage.name)
                    continue

                ctx = await asyncio.wait_for(
                    stage.execute(ctx),
                    timeout=self._stage_timeout_seconds,
                )
                latest_step = trace_builder.get_steps()[-1] if trace_builder.get_steps() else None
                await self._event_bus.emit(
                    Event(
                        event_type=INVESTIGATION_STAGE_COMPLETED,
                        data={
                            "investigation_id": str(ctx.investigation_id) if ctx.investigation_id else None,
                            "stage": stage.name,
                            "latest_step": latest_step,
                            "summary": trace_builder.get_summary(),
                        },
                        correlation_id=ctx.correlation_id,
                    )
                )
            except PipelineAbortError:
                logger.info("pipeline_aborted", stage=stage.name)
                break
            except Exception as exc:
                logger.exception(
                    "pipeline_stage_failed",
                    stage=stage.name,
                    investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
                    correlation_id=ctx.correlation_id,
                    error=str(exc),
                )
                try:
                    await stage.rollback(ctx)
                except Exception:
                    logger.exception("pipeline_stage_rollback_failed", stage=stage.name)

                await self._mark_failed(ctx, stage.name, str(exc))
                raise PipelineStageError(
                    message=f"Stage failed: {stage.name}",
                    stage_name=stage.name,
                    details={"error": str(exc)},
                ) from exc

        ctx.trace_steps = trace_builder.get_steps()
        return ctx

    async def _mark_failed(self, ctx: StageContext, stage_name: str, error_message: str) -> None:
        if self._uow_factory is None or ctx.investigation_id is None:
            return

        async with self._uow_factory() as uow:
            await uow.investigations.update(
                ctx.investigation_id,
                {
                    "status": InvestigationStatus.FAILED,
                    "error_message": f"{stage_name}: {error_message}"[:2000],
                    "completed_at": datetime.now(UTC),
                },
            )
            await uow.commit()
