from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/resolutions", status_code=201)
async def submit_resolution(payload: dict, request: Request, background_tasks: BackgroundTasks) -> dict:
    incident_id = UUID(payload["incident_id"])
    async with request.app.state.uow_factory() as uow:
        incident = await uow.incidents.get_by_id(incident_id)
        if incident is None:
            raise HTTPException(status_code=404, detail="Incident not found")
        resolution = await uow.resolutions.create(
            {
                "incident_id": incident_id,
                "root_cause": payload["root_cause"],
                "fix_applied": payload["fix_applied"],
                "was_ai_correct": payload.get("was_ai_correct"),
                "human_notes": payload.get("human_notes"),
            }
        )
        await uow.commit()

    async def _index_resolution() -> None:
        await request.app.state.knowledge_service.store_resolution(
            incident_id=incident.id,
            raw_error=incident.raw_error,
            root_cause=resolution.root_cause,
            fix_applied=resolution.fix_applied,
            classification=incident.parsed_error or {},
        )

    background_tasks.add_task(_index_resolution)
    return {"id": str(resolution.id)}


@router.get("/similar")
async def search_similar(request: Request, error: str = Query(...)) -> list[dict]:
    results = await request.app.state.knowledge_service.search_similar(error, classification=None)
    return [item.__dict__ for item in results]


@router.get("/patterns")
async def get_patterns(request: Request) -> list[dict]:
    patterns = await request.app.state.knowledge_service.get_patterns()
    return [item.__dict__ for item in patterns]
