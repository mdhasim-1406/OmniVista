from __future__ import annotations

from fastapi import APIRouter, Request

from src.schemas.api import MetricsResponse

router = APIRouter(tags=["metrics"])


@router.get("/metrics", response_model=MetricsResponse)
async def metrics(request: Request) -> MetricsResponse:
    async with request.app.state.uow_factory() as uow:
        inv = await uow.investigations.get_metrics()
        total_incidents = await uow.incidents.count()

    spend_summary = request.app.state.model_router.get_spend_summary()
    model_usage = {key: int(value) for key, value in spend_summary.get("per_model_calls", {}).items()}

    return MetricsResponse(
        total_incidents=total_incidents,
        total_investigations=int(inv["total_investigations"]),
        total_cost_cents=float(inv["total_cost_cents"]),
        avg_investigation_duration_ms=float(inv["avg_investigation_duration_ms"]),
        model_usage=model_usage,
        cache_hit_rate=0.0,
        investigations_by_status={k: int(v) for k, v in inv["investigations_by_status"].items()},
    )
