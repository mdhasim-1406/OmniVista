import asyncio
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.integrations.github.diffs import analyze_diff
from src.models.enums import LogSource, Severity
from src.models.hypothesis import Hypothesis
from src.models.trace_step import TraceStep
from src.repositories.unit_of_work import UnitOfWork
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


class DummyEventBus:
    async def emit(self, event):
        return None


class DummyNotification:
    async def notify_investigation_update(self, investigation_id, event_type, data):
        return None


class DummyLLM:
    async def classify(self, raw_error, correlation_id):
        from src.schemas.llm import ClassificationResult
        from src.llm.orchestrator import TraceData

        return ClassificationResult(
            severity=Severity.HIGH,
            category="runtime_error",
            language="python",
            framework="FastAPI",
            error_type="ValueError",
            one_line_summary="runtime error",
        ), TraceData(model_used="dummy", tokens_used=10, cost_cents=0.1, latency_ms=5, attempts=1, fell_back=False)

    async def generate_hypotheses(self, **kwargs):
        from src.schemas.llm import EvidenceItem, HypothesisItem, HypothesisList
        from src.llm.orchestrator import TraceData

        data = HypothesisList(
            hypotheses=[
                HypothesisItem(
                    rank=1,
                    title="Dependency mismatch",
                    description="A dependency changed behavior",
                    confidence=0.8,
                    evidence=[EvidenceItem(type="commit", reference="abc123", relevance="dependency file changed")],
                    affected_files=["pyproject.toml"],
                    reasoning="Recent dependency updates align with stack trace.",
                )
            ]
        )
        return data, TraceData(model_used="dummy", tokens_used=20, cost_cents=0.2, latency_ms=5, attempts=1, fell_back=False)

    async def verify_hypothesis(self, **kwargs):
        from src.schemas.llm import VerificationResult
        from src.llm.orchestrator import TraceData

        return VerificationResult(
            hypothesis_rank=1,
            status="confirmed",
            reasoning="Diff directly impacts failing code path.",
            additional_evidence=[],
        ), TraceData(model_used="dummy", tokens_used=15, cost_cents=0.15, latency_ms=5, attempts=1, fell_back=False)

    async def synthesize_verdict(self, **kwargs):
        from src.schemas.llm import RootCauseVerdict
        from src.llm.orchestrator import TraceData

        return RootCauseVerdict(
            root_cause="Dependency update introduced breaking API change.",
            explanation="The latest commit changed dependency constraints and runtime behavior.",
            fix_suggestion="Pin previous version and add compatibility patch.",
            confidence=0.82,
            contributing_factors=["insufficient regression tests"],
            prevention_advice="Add integration tests for dependency upgrades.",
        ), TraceData(model_used="dummy", tokens_used=25, cost_cents=0.25, latency_ms=5, attempts=1, fell_back=False)


class DummyKnowledge:
    async def search_similar(self, raw_error, classification):
        return []

    async def store_resolution(self, **kwargs):
        return None


class DummyGitHub:
    async def get_recent_commits(self, repo, branch="main", count=10):
        from src.schemas.github import CommitInfo

        return [
            CommitInfo(
                sha="abc123",
                message="Update deps",
                author="dev",
                timestamp="2026-02-13T00:00:00Z",
                url="https://example.com",
            )
        ]

    async def get_commit_diff(self, repo, sha):
        from src.schemas.github import DiffSummary, FileChange

        return DiffSummary(
            commit_sha=sha,
            files_changed=[FileChange(filename="pyproject.toml", status="modified", additions=4, deletions=1, patch="x")],
            has_dependency_change=True,
            has_config_change=False,
            total_additions=4,
            total_deletions=1,
        )


async def main() -> None:
    engine = create_async_engine("postgresql+asyncpg://synapse:synapse@localhost:55432/synapse")
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with UnitOfWork(factory) as uow:
        incident = await uow.incidents.create(
            {
                "fingerprint": uuid4().hex[:16],
                "title": "Test incident",
                "raw_error": "ValueError: bad value",
                "parsed_error": {"error_type": "ValueError", "error_message": "bad value"},
                "source": LogSource.API,
                "severity": Severity.HIGH,
                "repo_url": "owner/repo",
                "branch": "main",
                "metadata_": {},
            }
        )
        await uow.commit()

    trace_builder = TraceBuilder()
    stages = [
        ClassifyStage(DummyLLM(), trace_builder),
        MemoryLookupStage(DummyKnowledge(), trace_builder),
        ContextGatherStage(DummyGitHub(), analyze_diff, None, trace_builder),
        HypothesizeStage(DummyLLM(), trace_builder),
        VerifyStage(DummyLLM(), trace_builder),
        VerdictStage(DummyLLM(), trace_builder, ContextEngine()),
        LearnStage(DummyKnowledge(), trace_builder),
    ]
    pipeline = InvestigationPipeline(stages, DummyEventBus(), trace_builder)
    service = InvestigationService(UnitOfWork(factory), pipeline, DummyEventBus(), DummyNotification())

    investigation = await service.investigate(incident.id, str(uuid4()))

    async with factory() as session:
        trace_count = len((await session.execute(select(TraceStep).where(TraceStep.investigation_id == investigation.id))).scalars().all())
        hyp_count = len((await session.execute(select(Hypothesis).where(Hypothesis.investigation_id == investigation.id))).scalars().all())

    print("investigation_status", investigation.status.value)
    print("trace_steps", trace_count)
    print("hypotheses", hyp_count)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
