from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from src.schemas.investigation import InvestigationResponse, InvestigationSummary, TraceStepResponse

router = APIRouter(tags=["investigations"])


@router.get("/investigations/{investigation_id}", response_model=InvestigationResponse)
async def get_investigation(investigation_id: UUID, request: Request) -> InvestigationResponse:
    async with request.app.state.uow_factory() as uow:
        investigation = await uow.investigations.get_with_traces(investigation_id)
    if investigation is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return InvestigationResponse.model_validate(investigation)


@router.get("/investigations/{investigation_id}/trace", response_model=list[TraceStepResponse])
async def get_trace(investigation_id: UUID, request: Request) -> list[TraceStepResponse]:
    async with request.app.state.uow_factory() as uow:
        investigation = await uow.investigations.get_with_traces(investigation_id)
    if investigation is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return [TraceStepResponse.model_validate(step) for step in investigation.trace_steps]


@router.get("/incidents/{incident_id}/investigations", response_model=list[InvestigationSummary])
async def list_incident_investigations(incident_id: UUID, request: Request) -> list[InvestigationSummary]:
    async with request.app.state.uow_factory() as uow:
        incident = await uow.incidents.get_with_investigations(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return [InvestigationSummary.model_validate(item) for item in incident.investigations]
