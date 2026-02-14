from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.models.enums import IncidentStatus, InvestigationStatus, LogSource, Severity, StepType
from src.models.hypothesis import Hypothesis
from src.models.incident import Incident
from src.models.investigation import Investigation
from src.models.resolution import Resolution
from src.models.trace_step import TraceStep
from src.services.knowledge.vector_store import VectorStore


def _trace_templates(root_cause: str, fix: str, model: str) -> list[dict]:
    return [
        {
            "stage": StepType.CLASSIFICATION,
            "action": "Classified error severity and category",
            "result_data": {"severity": "HIGH", "category": "database_timeout"},
            "model_used": model,
            "tokens_used": 120,
            "cost_cents": 0.0,
        },
        {
            "stage": StepType.MEMORY_LOOKUP,
            "action": "Found similar incidents for reference",
            "result_data": {"count": 1},
            "model_used": None,
            "tokens_used": 0,
            "cost_cents": 0.0,
        },
        {
            "stage": StepType.CONTEXT_GATHERING,
            "action": "Gathered context from repository history",
            "result_data": {"commits": [{"sha": "a1b2c3d", "risk_score": 0.71}]},
            "model_used": None,
            "tokens_used": 0,
            "cost_cents": 0.0,
        },
        {
            "stage": StepType.HYPOTHESIS_GENERATION,
            "action": "Generated hypothesis #1: Dependency upgrade changed behavior",
            "result_data": {"rank": 1, "title": "Dependency upgrade changed behavior", "confidence": 0.82},
            "model_used": "deepseek/deepseek-r1-0528:free",
            "tokens_used": 650,
            "cost_cents": 0.0,
        },
        {
            "stage": StepType.HYPOTHESIS_VERIFICATION,
            "action": "Verified hypothesis #1: confirmed",
            "result_data": {"hypothesis_rank": 1, "status": "confirmed"},
            "model_used": "meta-llama/llama-3.3-70b-instruct:free",
            "tokens_used": 410,
            "cost_cents": 0.0,
        },
        {
            "stage": StepType.ROOT_CAUSE_SYNTHESIS,
            "action": "Determined root cause",
            "result_data": {
                "root_cause": root_cause,
                "fix_suggestion": fix,
                "confidence": 0.87,
            },
            "model_used": "deepseek/deepseek-r1-0528:free",
            "tokens_used": 540,
            "cost_cents": 0.0,
        },
        {
            "stage": StepType.LEARNING,
            "action": "Indexed findings in knowledge base for future reference",
            "result_data": {"indexed": True},
            "model_used": None,
            "tokens_used": 0,
            "cost_cents": 0.0,
        },
    ]


async def main() -> None:
    database_url = os.getenv("DATABASE_URL", "postgresql+asyncpg://synapse:synapse@localhost:55432/synapse")
    chroma_dir = os.getenv("CHROMADB_PERSIST_DIR", "./chromadb_data")
    engine = create_async_engine(database_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    vector_store = VectorStore(chroma_dir)

    sample_errors = [
        ("ConnectionRefusedError", "Could not connect to PostgreSQL", Severity.HIGH),
        ("TimeoutError", "Redis request timed out", Severity.HIGH),
        ("TypeError", "Cannot read properties of undefined", Severity.MEDIUM),
        ("MemoryError", "Out of memory in processing worker", Severity.CRITICAL),
        ("KeyError", "'user_id' missing in request context", Severity.MEDIUM),
    ]

    cached_root_cause = "psycopg2 upgrade introduced stricter timeout defaults"
    cached_fix = "Set connect_timeout=10 in DATABASE_URL and cap pool_size to 20"

    created_for_cache: list[tuple[str, str, str]] = []

    async with session_factory() as session:
        now = datetime.now(UTC)
        for idx, (err_type, message, severity) in enumerate(sample_errors, start=1):
            fingerprint = f"seed-{idx}-{uuid4().hex[:12]}"
            incident = Incident(
                fingerprint=fingerprint,
                title=f"[{err_type}] {message}",
                raw_error=(
                    "Traceback (most recent call last):\n"
                    f"  File '/srv/app/service_{idx}.py', line {40 + idx}, in handler\n"
                    f"    raise {err_type}('{message}')\n"
                    f"{err_type}: {message}"
                ),
                parsed_error={"error_type": err_type, "error_message": message},
                source=LogSource.API,
                severity=severity,
                status=IncidentStatus.OPEN,
                metadata_={"seed": True, "service": f"service-{idx}", "environment": "prod"},
                repo_url="owner/repo",
                branch="main",
            )
            session.add(incident)
            await session.flush()

            if idx <= 2:
                root_cause = cached_root_cause if idx == 1 else "Redis client timeout too low under burst traffic"
                fix = cached_fix if idx == 1 else "Increase Redis timeout to 5s and add retry with jitter"
                inv = Investigation(
                    incident_id=incident.id,
                    correlation_id=str(uuid4()),
                    status=InvestigationStatus.COMPLETED,
                    root_cause=root_cause,
                    fix_suggestion=fix,
                    confidence=0.87,
                    total_cost_cents=0.0,
                    total_tokens=1720,
                    models_used=[
                        "meta-llama/llama-3.3-70b-instruct:free",
                        "meta-llama/llama-3.3-70b-instruct:free",
                        "deepseek/deepseek-r1-0528:free",
                    ],
                    duration_ms=8700,
                    hypothesis_count=1,
                    commits_analyzed=6,
                    similar_incidents_found=1,
                    from_cache="false",
                    started_at=now,
                    completed_at=now,
                )
                session.add(inv)
                await session.flush()

                for sequence, template in enumerate(_trace_templates(root_cause, fix, inv.models_used[0]), start=1):
                    session.add(
                        TraceStep(
                        investigation_id=inv.id,
                            sequence=sequence,
                            stage=template["stage"],
                            action=template["action"],
                            result_data=template["result_data"],
                            result_summary=str(template["result_data"])[:300],
                            model_used=template["model_used"],
                            tokens_used=template["tokens_used"],
                            cost_cents=template["cost_cents"],
                            duration_ms=220,
                        )
                    )

                session.add(
                    Hypothesis(
                        investigation_id=inv.id,
                        rank=1,
                        title="Dependency upgrade changed connection behavior",
                        description="A recent dependency upgrade changed connection timeout defaults.",
                        confidence=0.82,
                        evidence=[{"type": "commit", "reference": "a1b2c3d", "relevance": "high"}],
                        affected_files=["requirements.txt", "src/db.py"],
                        verification_status="confirmed",
                        verification_reasoning="Commit diff confirms dependency version bump before outage.",
                    )
                )

                session.add(
                    Resolution(
                        incident_id=incident.id,
                        investigation_id=inv.id,
                        root_cause=root_cause,
                        fix_applied=fix,
                        fix_category="configuration",
                        was_ai_correct="true",
                        human_notes="Seeded for demo memory-lookup scenarios",
                        indexed_in_vector_store=True,
                    )
                )
                created_for_cache.append((str(incident.id), incident.raw_error, root_cause))

        await session.commit()

    if created_for_cache:
        for incident_id, raw_error, root_cause in created_for_cache:
            await vector_store.add(
                id=incident_id,
                text=f"{raw_error} | {root_cause}",
                metadata={
                    "incident_id": incident_id,
                    "classification": "severity=HIGH;category=database_timeout",
                    "root_cause": root_cause,
                    "fix_applied": cached_fix,
                    "was_verified": True,
                },
            )

    print("Seed complete: 5 incidents, 2 completed investigations, vector memory entries populated.")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
