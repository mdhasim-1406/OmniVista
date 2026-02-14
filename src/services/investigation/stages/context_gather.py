from __future__ import annotations

import time

import structlog

from src.models.enums import StepType
from src.services.investigation.context import StageContext
from src.services.investigation.stages.base import BaseStage
from src.services.investigation.trace_builder import TraceBuilder

logger = structlog.get_logger()


class ContextGatherStage(BaseStage):
    def __init__(self, github_client, diff_analyzer, default_repo: str | None, trace_builder: TraceBuilder) -> None:
        self._github = github_client
        self._analyze_diff = diff_analyzer
        self._default_repo = default_repo
        self._trace = trace_builder

    @property
    def name(self) -> str:
        return "context_gathering"

    async def should_execute(self, ctx: StageContext) -> bool:
        return bool(ctx.repo_url or self._default_repo)

    async def execute(self, ctx: StageContext) -> StageContext:
        start = time.perf_counter()
        logger.info("stage_executing", stage=self.name, has_llm=True)
        trace_builder = ctx.trace_builder or self._trace
        repo = ctx.repo_url or self._default_repo
        if repo is None:
            trace_builder.add_step(
                stage=StepType.CONTEXT_GATHERING,
                action="No repository configured, skipping commit analysis",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
            return ctx

        try:
            commits = await self._github.get_recent_commits(repo=repo, branch=ctx.branch or "main", count=10)
            commit_rows: list[dict[str, object]] = []
            for commit in commits:
                diff = await self._github.get_commit_diff(repo, commit.sha)
                analysis = self._analyze_diff(diff)
                row = {
                    "sha": commit.sha,
                    "message": commit.message,
                    "author": commit.author,
                    "timestamp": commit.timestamp,
                    "files_changed": [file.model_dump() for file in diff.files_changed],
                    "has_dependency_change": analysis.has_dependency_change,
                    "has_config_change": analysis.has_config_change,
                    "risk_score": analysis.risk_score,
                }
                commit_rows.append(row)

            commit_rows.sort(key=lambda item: float(item["risk_score"]), reverse=True)
            ctx.commits = commit_rows
            trace_builder.add_step(
                stage=StepType.CONTEXT_GATHERING,
                action=f"Gathered context from last {len(commit_rows)} commits",
                result={"commits": [{"sha": c["sha"], "risk_score": c["risk_score"]} for c in commit_rows]},
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        except Exception as exc:
            logger.error(
                "stage_fell_back",
                stage=self.name,
                error=str(exc),
                error_type=type(exc).__name__,
                exc_info=True,
            )
            ctx.commits = []
            trace_builder.add_step(
                stage=StepType.CONTEXT_GATHERING,
                action="Context gathering degraded: repository data unavailable",
                result={"repo": repo, "branch": ctx.branch or "main", "error": str(exc)[:200]},
                reasoning="Continuing investigation without commit context.",
                duration_ms=int((time.perf_counter() - start) * 1000),
            )
        return ctx

    async def rollback(self, ctx: StageContext) -> None:
        return None
