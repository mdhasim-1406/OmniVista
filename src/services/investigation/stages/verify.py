from __future__ import annotations

import time

import structlog

from src.models.enums import Severity, StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class VerifyStage(BaseStage):
    def __init__(self, llm_orchestrator, trace_builder: TraceBuilder) -> None:
        self._llm = llm_orchestrator
        self._trace = trace_builder

    @property
    def name(self) -> str:
        return "hypothesis_verification"

    async def should_execute(self, ctx: StageContext) -> bool:
        return True

    async def execute(self, ctx: StageContext) -> StageContext:
        stage_start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        try:
            if not ctx.hypotheses:
                trace_builder.add_step(
                    stage=StepType.HYPOTHESIS_VERIFICATION,
                    action="No hypotheses available for verification",
                    reasoning="Hypothesis generation did not produce candidates.",
                    duration_ms=int((time.perf_counter() - stage_start) * 1000),
                )
                ctx.verified_hypotheses = []
                return ctx

            verified: list[dict[str, object]] = []
            for hypothesis in ctx.hypotheses[:3]:
                hypothesis_start = time.perf_counter()
                evidence_commit = ""
                if hypothesis.get("evidence"):
                    first = hypothesis["evidence"][0]
                    evidence_commit = str(first.get("reference", ""))

                commit = next((item for item in ctx.commits if item.get("sha") == evidence_commit), None)
                diff_text = str(commit) if commit is not None else "No commit diff available"

                try:
                    result, trace = await self._llm.verify_hypothesis(
                        hypothesis=hypothesis,
                        commit_diff=diff_text,
                        raw_error=ctx.raw_error,
                        severity=ctx.severity or Severity.MEDIUM,
                        correlation_id=ctx.correlation_id,
                    )
                    merged = {
                        **hypothesis,
                        "verification_status": result.status,
                        "verification_reasoning": result.reasoning,
                    }
                    ctx.total_cost_cents += trace.cost_cents
                    ctx.total_tokens += trace.tokens_used
                    ctx.models_used.append(trace.model_used)

                    trace_builder.add_step(
                        stage=StepType.HYPOTHESIS_VERIFICATION,
                        action=f"Verified hypothesis #{hypothesis['rank']}: {result.status}",
                        result=result.model_dump(),
                        model_used=trace.model_used,
                        tokens=trace.tokens_used,
                        cost=trace.cost_cents,
                        reasoning=result.reasoning,
                        duration_ms=int((time.perf_counter() - hypothesis_start) * 1000),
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
                        "verify_stage_hypothesis_failed",
                        investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
                        correlation_id=ctx.correlation_id,
                        hypothesis_rank=hypothesis.get("rank"),
                        error=str(exc),
                    )
                    merged = {
                        **hypothesis,
                        "verification_status": "unknown",
                        "verification_reasoning": "Verification degraded because LLM provider was unavailable.",
                    }
                    trace_builder.add_step(
                        stage=StepType.HYPOTHESIS_VERIFICATION,
                        action=f"Fallback verification for hypothesis #{hypothesis['rank']}",
                        result={
                            "hypothesis_rank": hypothesis.get("rank"),
                            "status": "unknown",
                        },
                        reasoning="Stored a non-blocking verification result to continue synthesis.",
                        duration_ms=int((time.perf_counter() - hypothesis_start) * 1000),
                    )

                verified.append(merged)

            ctx.verified_hypotheses = verified
        except Exception as exc:
            logger.error(
                "stage_fell_back",
                stage=self.name,
                error=str(exc),
                error_type=type(exc).__name__,
                exc_info=True,
            )
            logger.exception(
                "verify_stage_failed",
                investigation_id=str(ctx.investigation_id) if ctx.investigation_id else None,
                correlation_id=ctx.correlation_id,
                error=str(exc),
            )
            trace_builder.add_step(
                stage=StepType.HYPOTHESIS_VERIFICATION,
                action="Verification degraded due to unexpected stage error",
                reasoning="Verification stage recovered with empty verified hypotheses.",
                duration_ms=int((time.perf_counter() - stage_start) * 1000),
            )
            ctx.verified_hypotheses = []
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
