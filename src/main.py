from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.router import v1_router
from src.api.v1.health import router as health_router
from src.core.config import Settings, get_settings
from src.core.database import async_engine, check_db_health
from src.core.events import (
    INVESTIGATION_COMPLETED,
    INVESTIGATION_FAILED,
    INVESTIGATION_STAGE_COMPLETED,
    INVESTIGATION_STARTED,
    event_bus,
)
from src.core.logging import setup_logging
from src.core.middleware.correlation import CorrelationMiddleware
from src.core.middleware.error_handler import register_exception_handlers
from src.core.middleware.rate_limiter import RateLimiterMiddleware
from src.core.middleware.timing import TimingMiddleware
from src.core.redis import redis_manager
from src.integrations.github.client import GitHubClient
from src.integrations.github.diffs import analyze_diff
from src.integrations.openrouter.client import OpenRouterClient
from src.integrations.openrouter.cost_tracker import CostTracker
from src.integrations.openrouter.router import ModelRouter
from src.llm.orchestrator import LLMOrchestrator
from src.repositories.unit_of_work import UnitOfWork
from src.services.ingestion.enricher import Enricher
from src.services.ingestion.fingerprinter import Fingerprinter
from src.services.ingestion.parsers.generic_log import GenericLogParser
from src.services.ingestion.parsers.javascript_error import JavaScriptErrorParser
from src.services.ingestion.parsers.python_traceback import PythonTracebackParser
from src.services.ingestion.service import IngestionService
from src.services.investigation.context_engine import ContextEngine
from src.services.investigation.pipeline import InvestigationPipeline
from src.services.investigation.service import InvestigationService
from src.services.investigation.stages.classify import ClassifyStage
from src.services.investigation.stages.context_gather import ContextGatherStage
from src.services.investigation.stages.hypothesize import HypothesizeStage
from src.services.investigation.stages.learn import LearnStage
from src.services.investigation.stages.memory_lookup import MemoryLookupStage
from src.services.investigation.stages.verdict import VerdictStage
from src.services.investigation.stages.verify import VerifyStage
from src.services.investigation.trace_builder import TraceBuilder
from src.services.knowledge.service import KnowledgeService
from src.services.knowledge.vector_store import VectorStore
from src.services.notification.channels.websocket import WebSocketManager
from src.services.notification.service import NotificationService
from src.services.triage.rules_engine import RulesEngine
from src.services.triage.service import TriageService

logger = structlog.get_logger()


def create_app() -> FastAPI:
    settings: Settings = get_settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        Path(settings.chromadb_persist_dir).mkdir(parents=True, exist_ok=True)

        await redis_manager.connect()
        redis_ok = await redis_manager.health_check()
        db_ok = await check_db_health()

        redis_client = redis_manager.get_client()

        app.state.db_session_factory = None
        app.state.uow_factory = UnitOfWork
        app.state.redis_manager = redis_manager
        app.state.openrouter_client = OpenRouterClient(
            api_key=settings.openrouter_api_key.get_secret_value(),
            base_url=settings.openrouter_base_url,
        )
        logger.info(
            "openrouter_startup",
            api_key_loaded_len=len(settings.openrouter_api_key.get_secret_value()),
            base_url=settings.openrouter_base_url,
        )
        logger.info(
            "circuit_state",
            state=app.state.openrouter_client.circuit_state,
        )
        app.state.github_client = GitHubClient(token=settings.github_token)
        app.state.event_bus = event_bus
        app.state.chromadb_client = VectorStore(settings.chromadb_persist_dir)
        app.state.websocket_manager = WebSocketManager()
        app.state.notification_service = NotificationService(app.state.websocket_manager)

        async def _forward_stage_event(event) -> None:
            investigation_id = event.data.get("investigation_id")
            if not investigation_id:
                return
            await app.state.websocket_manager.send_to_investigation(
                investigation_id=investigation_id,
                message={
                    "type": "investigation_stage_completed",
                    "data": event.data,
                },
            )

        async def _forward_started_event(event) -> None:
            investigation_id = event.data.get("investigation_id")
            if not investigation_id:
                return
            await app.state.websocket_manager.send_to_investigation(
                investigation_id=investigation_id,
                message={"type": "investigation_started", "data": event.data},
            )

        async def _forward_completed_event(event) -> None:
            investigation_id = event.data.get("investigation_id")
            if not investigation_id:
                return
            await app.state.websocket_manager.send_to_investigation(
                investigation_id=investigation_id,
                message={"type": "investigation_completed", "data": event.data},
            )

        async def _forward_failed_event(event) -> None:
            investigation_id = event.data.get("investigation_id")
            if not investigation_id:
                return
            await app.state.websocket_manager.send_to_investigation(
                investigation_id=investigation_id,
                message={"type": "investigation_failed", "data": event.data},
            )

        event_bus.subscribe_local(INVESTIGATION_STAGE_COMPLETED, _forward_stage_event)
        event_bus.subscribe_local(INVESTIGATION_STARTED, _forward_started_event)
        event_bus.subscribe_local(INVESTIGATION_COMPLETED, _forward_completed_event)
        event_bus.subscribe_local(INVESTIGATION_FAILED, _forward_failed_event)

        model_router = ModelRouter(monthly_budget_cents=settings.monthly_budget_cents)
        cost_tracker = CostTracker(redis_client)
        llm_orchestrator = LLMOrchestrator(app.state.openrouter_client, model_router, cost_tracker)

        resolution_repo_provider = UnitOfWork()
        knowledge_service = KnowledgeService(
            app.state.chromadb_client,
            resolution_repo_provider.resolutions if hasattr(resolution_repo_provider, "resolutions") else None,
        )
        # Simplest implementation choice: resolution repository access is routed through UoW in endpoint/task paths.
        app.state.knowledge_service = knowledge_service
        app.state.model_router = model_router

        uow_factory = UnitOfWork
        app.state.uow_factory = uow_factory

        ingestion_service = IngestionService(
            uow=uow_factory(),
            event_bus=event_bus,
            parsers=[PythonTracebackParser(), JavaScriptErrorParser(), GenericLogParser()],
            fingerprinter=Fingerprinter(),
            enricher=Enricher(),
        )
        triage_service = TriageService(
            uow=uow_factory(),
            llm_orchestrator=llm_orchestrator,
            rules_engine=RulesEngine(),
            event_bus=event_bus,
        )

        trace_builder = TraceBuilder()
        context_engine = ContextEngine()
        pipeline = InvestigationPipeline(
            stages=[
                ClassifyStage(llm_orchestrator, trace_builder),
                MemoryLookupStage(knowledge_service, trace_builder),
                ContextGatherStage(
                    app.state.github_client,
                    analyze_diff,
                    settings.github_default_repo,
                    trace_builder,
                ),
                HypothesizeStage(llm_orchestrator, trace_builder),
                VerifyStage(llm_orchestrator, trace_builder),
                VerdictStage(llm_orchestrator, trace_builder, context_engine),
                LearnStage(knowledge_service, trace_builder),
            ],
            event_bus=event_bus,
            trace_builder=trace_builder,
            uow_factory=uow_factory,
            trace_builder_factory=TraceBuilder,
        )
        investigation_service = InvestigationService(
            uow=uow_factory(),
            pipeline=pipeline,
            event_bus=event_bus,
            notification_service=app.state.notification_service,
        )

        app.state.ingestion_service = ingestion_service
        app.state.triage_service = triage_service
        app.state.investigation_service = investigation_service
        app.state.llm_orchestrator = llm_orchestrator
        app.state.logger = logger

        logger.info(
            "synapse_started",
            environment=settings.environment,
            redis_ok=redis_ok,
            postgres_ok=db_ok,
        )

        try:
            yield
        finally:
            if app.state.openrouter_client is not None:
                await app.state.openrouter_client.close()
            if app.state.github_client is not None:
                await app.state.github_client.close()
            await redis_manager.disconnect()
            await async_engine.dispose()
            logger.info("synapse_shutdown")

    app = FastAPI(
        title="Synapse",
        version="1.0.0",
        description="Automated contextual incident triage and root cause analysis system",
        lifespan=lifespan,
    )

    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationMiddleware)
    app.add_middleware(TimingMiddleware)
    app.add_middleware(RateLimiterMiddleware)
    # Simplest implementation choice: global exception handlers are used instead of a dedicated middleware class.
    register_exception_handlers(app)

    app.include_router(v1_router)
    app.include_router(health_router)
    return app


app = create_app()
