from __future__ import annotations

import time
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import delete

from src.core.events import Event, INVESTIGATION_COMPLETED, INVESTIGATION_FAILED, INVESTIGATION_STARTED
from src.models.enums import InvestigationStatus, IncidentStatus
from src.services.investigation.context import StageContext

logger = structlog.get_logger()


class InvestigationService:
    def __init__(self, uow, pipeline, event_bus, notification_service) -> None:
        self._uow = uow
        self._pipeline = pipeline
        self._event_bus = event_bus
        self._notifications = notification_service

    async def mark_investigation_failed(self, investigation_id: UUID, error_message: str) -> None:
        async with self._uow:
            await self._uow.investigations.update(
                investigation_id,
                {
                    "status": InvestigationStatus.FAILED,
                    "error_message": error_message[:2000],
                    "completed_at": datetime.now(UTC),
                },
            )
            await self._uow.commit()

    async def create_investigation(self, incident_id: UUID, correlation_id: str):
        async with self._uow:
            incident = await self._uow.incidents.get_by_id(incident_id)
            if incident is None:
                msg = f"Incident {incident_id} not found"
                raise ValueError(msg)

            active = await self._uow.investigations.get_active_for_incident(incident_id)
            if active is not None:
                return active

            incident.status = IncidentStatus.INVESTIGATING
            investigation = await self._uow.investigations.create(
                {
                    "incident_id": incident.id,
                    "correlation_id": correlation_id,
                    "status": InvestigationStatus.QUEUED,
                }
            )
            await self._uow.commit()
        return investigation

    async def investigate(self, incident_id: UUID, correlation_id: str, investigation_id: UUID | None = None):
        logger.info(
            "INVESTIGATION_SERVICE_ENTERED",
            incident_id=str(incident_id),
            investigation_id=str(investigation_id) if investigation_id else None,
            correlation_id=correlation_id,
        )
        started_perf = time.perf_counter()

        if investigation_id is None:
            investigation = await self.create_investigation(incident_id, correlation_id)
            incident_pk = investigation.incident_id
            async with self._uow:
                incident = await self._uow.incidents.get_by_id(incident_id)
                if incident is None:
                    msg = f"Incident {incident_id} not found"
                    raise ValueError(msg)
        else:
            async with self._uow:
                incident = await self._uow.incidents.get_by_id(incident_id)
                if incident is None:
                    msg = f"Incident {incident_id} not found"
                    raise ValueError(msg)
                existing = await self._uow.investigations.get_by_id(investigation_id)
                if existing is None:
                    msg = f"Investigation {investigation_id} not found"
                    raise ValueError(msg)
                if existing.status == InvestigationStatus.RUNNING:
                    logger.info(
                        "investigation_already_running",
                        investigation_id=str(existing.id),
                        incident_id=str(incident_id),
                        correlation_id=correlation_id,
                    )
                    return existing
                investigation = existing
                incident_pk = incident.id

        ctx = StageContext(
            incident_id=incident_pk,
            investigation_id=investigation.id,
            raw_error=incident.raw_error,
            repo_url=incident.repo_url,
            branch=incident.branch,
            correlation_id=correlation_id,
            severity=incident.severity,
            classification=None,
        )

        try:
            async with self._uow:
                claimed = await self._uow.investigations.claim_queued_for_run(investigation.id)
                if not claimed:
                    current = await self._uow.investigations.get_by_id(investigation.id)
                    if current is not None and current.status in {
                        InvestigationStatus.RUNNING,
                        InvestigationStatus.COMPLETED,
                        InvestigationStatus.FAILED,
                        InvestigationStatus.ABORTED,
                    }:
                        logger.info(
                            "investigation_claim_skipped",
                            investigation_id=str(investigation.id),
                            incident_id=str(incident.id),
                            status=current.status.value,
                            correlation_id=correlation_id,
                        )
                        return current
                await self._uow.commit()

            await self._event_bus.emit(
                Event(
                    event_type=INVESTIGATION_STARTED,
                    data={"investigation_id": str(investigation.id), "incident_id": str(incident.id)},
                    correlation_id=correlation_id,
                )
            )

            try:
                ctx = await self._pipeline.run(ctx)
            except Exception as exc:
                logger.exception(
                    "investigation_pipeline_failed",
                    investigation_id=str(investigation.id),
                    incident_id=str(incident.id),
                    correlation_id=correlation_id,
                    error=str(exc),
                )
                await self.mark_investigation_failed(investigation.id, f"pipeline: {exc}")
                raise

            duration_ms = int((time.perf_counter() - started_perf) * 1000)
            async with self._uow:
                updated = await self._uow.investigations.update(
                    investigation.id,
                    {
                        "status": InvestigationStatus.COMPLETED,
                        "root_cause": ctx.root_cause,
                        "fix_suggestion": ctx.fix_suggestion,
                        "confidence": ctx.confidence,
                        "total_cost_cents": ctx.total_cost_cents,
                        "total_tokens": ctx.total_tokens,
                        "models_used": list(dict.fromkeys(ctx.models_used)),
                        "hypothesis_count": len(ctx.hypotheses),
                        "commits_analyzed": len(ctx.commits),
                        "similar_incidents_found": len(ctx.similar_incidents),
                        "from_cache": ctx.from_cache,
                        "duration_ms": duration_ms,
                        "completed_at": datetime.now(UTC),
                    },
                )

                from src.models.trace_step import TraceStep
                from src.models.hypothesis import Hypothesis

                await self._uow.session.execute(delete(TraceStep).where(TraceStep.investigation_id == investigation.id))
                await self._uow.session.execute(
                    delete(Hypothesis).where(Hypothesis.investigation_id == investigation.id)
                )

                for step in ctx.trace_steps:
                    self._uow.session.add(
                        TraceStep(
                            investigation_id=investigation.id,
                            sequence=step["sequence"],
                            stage=step["stage"],
                            action=step["action"],
                            result_data=step.get("result_data"),
                            result_summary=step.get("result_summary"),
                            model_used=step.get("model_used"),
                            tokens_used=step.get("tokens_used", 0),
                            cost_cents=step.get("cost_cents", 0.0),
                            reasoning=step.get("reasoning"),
                            duration_ms=step.get("duration_ms"),
                            was_cached=step.get("was_cached", False),
                            self_correction_attempts=step.get("self_correction_attempts", 0),
                        )
                    )

                for hypothesis in ctx.hypotheses:
                    self._uow.session.add(
                        Hypothesis(
                            investigation_id=investigation.id,
                            rank=int(hypothesis.get("rank", 0)),
                            title=str(hypothesis.get("title", "")),
                            description=str(hypothesis.get("description", "")),
                            confidence=float(hypothesis.get("confidence", 0.0)),
                            evidence=hypothesis.get("evidence", []),
                            affected_files=hypothesis.get("affected_files", []),
                            verification_status=str(hypothesis.get("verification_status", "pending")),
                            verification_reasoning=hypothesis.get("verification_reasoning"),
                        )
                    )

                await self._uow.commit()

            await self._event_bus.emit(
                Event(
                    event_type=INVESTIGATION_COMPLETED,
                    data={
                        "investigation_id": str(investigation.id),
                        "confidence": ctx.confidence,
                        "cost": ctx.total_cost_cents,
                    },
                    correlation_id=correlation_id,
                )
            )
            await self._notifications.notify_investigation_update(
                investigation_id=investigation.id,
                event_type="investigation_completed",
                data={"confidence": ctx.confidence, "root_cause": ctx.root_cause},
            )
            return updated
        except Exception as exc:
            await self.mark_investigation_failed(investigation.id, str(exc))

            await self._event_bus.emit(
                Event(
                    event_type=INVESTIGATION_FAILED,
                    data={"investigation_id": str(investigation.id), "error": str(exc)},
                    correlation_id=correlation_id,
                )
            )
            raise
