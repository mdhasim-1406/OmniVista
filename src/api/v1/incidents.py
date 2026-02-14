from __future__ import annotations

from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response

from src.models.enums import IncidentStatus, LogSource, Severity
from src.schemas.incident import IncidentCreate, IncidentListResponse, IncidentResponse

router = APIRouter(prefix="/incidents", tags=["incidents"])
logger = structlog.get_logger()


@router.post("", response_model=IncidentResponse, status_code=201)
async def create_incident(
    payload: IncidentCreate,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
) -> IncidentResponse:
    ingestion = request.app.state.ingestion_service
    triage = request.app.state.triage_service
    incident, is_new = await ingestion.ingest(
        raw_error=payload.raw_error,
        source=LogSource(payload.source),
        repo_url=payload.repo_url,
        branch=payload.branch,
        metadata=payload.metadata,
    )

    if not is_new:
        response.status_code = 200
        response.headers["X-Deduplicated"] = "true"

    correlation_id = getattr(request.state, "correlation_id", str(uuid4()))

    async def _post_ingest() -> None:
        try:
            classification = await triage.triage(incident.id, correlation_id)
            if classification.severity in {Severity.HIGH, Severity.CRITICAL}:
                await request.app.state.investigation_service.investigate(incident.id, correlation_id)
        except Exception as exc:
            logger.exception(
                "post_ingest_background_failed",
                incident_id=str(incident.id),
                correlation_id=correlation_id,
                error=str(exc),
            )

    background_tasks.add_task(_post_ingest)

    latest = None
    return IncidentResponse.model_validate(
        {
            **incident.__dict__,
            "investigation_count": 0,
            "latest_investigation_status": latest,
        }
    )


@router.get("", response_model=IncidentListResponse)
async def list_incidents(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    severity: Severity | None = None,
    status: IncidentStatus | None = None,
    search: str = "",
) -> IncidentListResponse:
    skip = (page - 1) * page_size
    async with request.app.state.uow_factory() as uow:
        incidents, total = await uow.incidents.search(search, severity, status, skip=skip, limit=page_size)

    return IncidentListResponse(
        incidents=[IncidentResponse.model_validate({**item.__dict__}) for item in incidents],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{incident_id}", response_model=IncidentResponse)
async def get_incident(incident_id: UUID, request: Request) -> IncidentResponse:
    async with request.app.state.uow_factory() as uow:
        incident = await uow.incidents.get_with_investigations(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    latest = incident.investigations[-1].status.value if incident.investigations else None
    return IncidentResponse.model_validate(
        {
            **incident.__dict__,
            "investigation_count": len(incident.investigations),
            "latest_investigation_status": latest,
        }
    )


@router.post("/{incident_id}/investigate", status_code=202)
async def trigger_investigation(
    incident_id: UUID,
    request: Request,
    background_tasks: BackgroundTasks,
) -> dict[str, str]:
    active = None
    async with request.app.state.uow_factory() as uow:
        get_active = getattr(uow.investigations, "get_active_for_incident", None)
        if callable(get_active):
            active = await get_active(incident_id)

    if active is not None:
        return {
            "investigation_id": str(active.id),
            "correlation_id": active.correlation_id,
            "message": "Investigation already running",
        }

    correlation_id = str(uuid4())
    investigation = await request.app.state.investigation_service.create_investigation(
        incident_id,
        correlation_id,
    )

    async def _run() -> None:
        logger.info("INVESTIGATION_TASK_STARTED", investigation_id=str(investigation.id))
        try:
            await request.app.state.investigation_service.investigate(
                incident_id,
                correlation_id,
                investigation_id=investigation.id,
            )
        except Exception as exc:
            logger.exception(
                "manual_investigation_background_failed",
                incident_id=str(incident_id),
                investigation_id=str(investigation.id),
                correlation_id=correlation_id,
                error=str(exc),
            )
            await request.app.state.investigation_service.mark_investigation_failed(
                investigation.id,
                f"background_task: {exc}",
            )

    background_tasks.add_task(_run)
    return {
        "investigation_id": str(investigation.id),
        "correlation_id": correlation_id,
        "message": "Investigation queued",
    }


@router.patch("/{incident_id}")
async def update_incident(incident_id: UUID, request: Request, payload: dict) -> dict:
    allowed = {"status", "severity", "metadata_"}
    updates = {key: value for key, value in payload.items() if key in allowed}
    async with request.app.state.uow_factory() as uow:
        incident = await uow.incidents.update(incident_id, updates)
        await uow.commit()
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return {"id": str(incident.id), "updated": True}
