import pytest

from src.core.exceptions import PipelineAbortError, PipelineStageError
from src.models.enums import Severity
from src.services.investigation.context import StageContext
from src.services.investigation.pipeline import InvestigationPipeline
from src.services.investigation.stages.base import BaseStage


class DummyStage(BaseStage):
    def __init__(self, name: str, should=True, fail=False, abort=False):
        self._name = name
        self._should = should
        self._fail = fail
        self._abort = abort
        self.executed = 0
        self.rolled_back = 0

    @property
    def name(self):
        return self._name

    async def should_execute(self, ctx):
        return self._should

    async def execute(self, ctx):
        self.executed += 1
        if self._abort:
            raise PipelineAbortError(message="abort")
        if self._fail:
            raise RuntimeError("stage failed")
        return ctx

    async def rollback(self, ctx):
        self.rolled_back += 1
        return None


class EventBus:
    def __init__(self):
        self.events = []

    async def emit(self, event):
        self.events.append(event)
        return None


class TraceBuilder:
    def __init__(self):
        self.reset_count = 0

    def reset(self):
        self.reset_count += 1

    def get_summary(self):
        return "ok"

    def get_steps(self):
        return []


@pytest.mark.asyncio
async def test_pipeline_runs_stages():
    bus = EventBus()
    trace = TraceBuilder()
    a = DummyStage("a")
    b = DummyStage("b")
    pipeline = InvestigationPipeline([a, b], bus, trace)
    ctx = StageContext(incident_id="x", investigation_id=None, raw_error="e", repo_url=None, branch=None, correlation_id="c")
    out = await pipeline.run(ctx)
    assert out is ctx
    assert a.executed == 1
    assert b.executed == 1
    assert trace.reset_count == 1


@pytest.mark.asyncio
async def test_pipeline_skips_stage_when_should_execute_false():
    bus = EventBus()
    trace = TraceBuilder()
    skip = DummyStage("skip", should=False)
    run = DummyStage("run")
    pipeline = InvestigationPipeline([skip, run], bus, trace)
    ctx = StageContext(incident_id="x", investigation_id=None, raw_error="e", repo_url=None, branch=None, correlation_id="c")
    await pipeline.run(ctx)
    assert skip.executed == 0
    assert run.executed == 1


@pytest.mark.asyncio
async def test_pipeline_fails_fast_after_stage_failure():
    bus = EventBus()
    trace = TraceBuilder()
    fail = DummyStage("fail", fail=True)
    run = DummyStage("run")
    pipeline = InvestigationPipeline([fail, run], bus, trace)
    ctx = StageContext(incident_id="x", investigation_id=None, raw_error="e", repo_url=None, branch=None, correlation_id="c", severity=Severity.MEDIUM)
    with pytest.raises(PipelineStageError):
        await pipeline.run(ctx)
    assert fail.rolled_back == 1
    assert run.executed == 0


@pytest.mark.asyncio
async def test_pipeline_raises_on_critical_failure():
    bus = EventBus()
    trace = TraceBuilder()
    fail = DummyStage("fail", fail=True)
    pipeline = InvestigationPipeline([fail], bus, trace)
    ctx = StageContext(incident_id="x", investigation_id=None, raw_error="e", repo_url=None, branch=None, correlation_id="c", severity=Severity.CRITICAL)
    with pytest.raises(PipelineStageError):
        await pipeline.run(ctx)
    assert fail.rolled_back == 1


@pytest.mark.asyncio
async def test_pipeline_abort_stops_following_stages():
    bus = EventBus()
    trace = TraceBuilder()
    abort = DummyStage("abort", abort=True)
    never = DummyStage("never")
    pipeline = InvestigationPipeline([abort, never], bus, trace)
    ctx = StageContext(incident_id="x", investigation_id=None, raw_error="e", repo_url=None, branch=None, correlation_id="c")
    await pipeline.run(ctx)
    assert abort.executed == 1
    assert never.executed == 0


@pytest.mark.asyncio
async def test_pipeline_resets_trace_each_run():
    bus = EventBus()
    trace = TraceBuilder()
    pipeline = InvestigationPipeline([DummyStage("a")], bus, trace)
    ctx = StageContext(incident_id="x", investigation_id=None, raw_error="e", repo_url=None, branch=None, correlation_id="c")
    await pipeline.run(ctx)
    await pipeline.run(ctx)
    assert trace.reset_count == 2
