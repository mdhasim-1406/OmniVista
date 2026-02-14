from __future__ import annotations

from fastapi import APIRouter

from src.api.v1.health import router as health_router
from src.api.v1.incidents import router as incidents_router
from src.api.v1.investigations import router as investigations_router
from src.api.v1.knowledge import router as knowledge_router
from src.api.v1.metrics import router as metrics_router
from src.api.v1.webhooks import router as webhooks_router
from src.api.v1.ws import router as ws_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(health_router)
v1_router.include_router(incidents_router)
v1_router.include_router(investigations_router)
v1_router.include_router(knowledge_router)
v1_router.include_router(webhooks_router)
v1_router.include_router(metrics_router)
v1_router.include_router(ws_router)
