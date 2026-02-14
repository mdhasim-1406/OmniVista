import pytest
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from src.main import app
from src.models.enums import IncidentStatus, InvestigationStatus, LogSource, Severity


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_health_endpoint_ok(monkeypatch):
    monkeypatch.setattr("src.api.v1.health.check_db_health", lambda: _async_value(True))
    monkeypatch.setattr("src.api.v1.health.redis_manager.health_check", lambda: _async_value(True))
    app.state.settings = SimpleNamespace(chromadb_persist_dir="./chromadb_data")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] in {"healthy", "degraded"}


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_metrics_endpoint(monkeypatch):
    app.state.model_router = SimpleNamespace(get_spend_summary=lambda: {"per_model_calls": {"m1": 2}})
    app.state.uow_factory = lambda: _FakeUow(
        incidents_repo=SimpleNamespace(count=lambda: _async_value(7)),
        investigations_repo=SimpleNamespace(
            get_metrics=lambda: _async_value(
                {
                    "total_investigations": 3,
                    "avg_investigation_duration_ms": 111.0,
                    "total_cost_cents": 0.0,
                    "investigations_by_status": {"COMPLETED": 3},
                }
            )
        ),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/metrics")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_incidents"] == 7
    assert payload["model_usage"]["m1"] == 2


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_create_incident_returns_201():
    incident = _fake_incident()
    app.state.ingestion_service = SimpleNamespace(ingest=lambda **kwargs: _async_value((incident, True)))
    app.state.triage_service = SimpleNamespace(
        triage=lambda *args, **kwargs: _async_value(SimpleNamespace(severity=Severity.MEDIUM))
    )
    app.state.investigation_service = SimpleNamespace(investigate=lambda *args, **kwargs: _async_value(None))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/incidents",
            json={"raw_error": "Traceback (most recent call last):\nValueError: bad", "source": "API", "metadata": {}},
        )
    assert response.status_code == 201
    assert response.json()["id"] == str(incident.id)


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_create_incident_deduplicated_returns_200_and_header():
    incident = _fake_incident()
    app.state.ingestion_service = SimpleNamespace(ingest=lambda **kwargs: _async_value((incident, False)))
    app.state.triage_service = SimpleNamespace(
        triage=lambda *args, **kwargs: _async_value(SimpleNamespace(severity=Severity.MEDIUM))
    )
    app.state.investigation_service = SimpleNamespace(investigate=lambda *args, **kwargs: _async_value(None))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/incidents",
            json={"raw_error": "Traceback (most recent call last):\nValueError: bad", "source": "API", "metadata": {}},
        )
    assert response.status_code == 200
    assert response.headers.get("X-Deduplicated") == "true"


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_list_incidents_returns_paginated_payload():
    incident = _fake_incident()
    app.state.uow_factory = lambda: _FakeUow(
        incidents_repo=SimpleNamespace(search=lambda *args, **kwargs: _async_value(([incident], 1))),
        investigations_repo=SimpleNamespace(),
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/incidents?page=1&page_size=5")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert len(payload["incidents"]) == 1


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_get_incident_not_found_returns_404():
    app.state.uow_factory = lambda: _FakeUow(
        incidents_repo=SimpleNamespace(get_with_investigations=lambda *_: _async_value(None)),
        investigations_repo=SimpleNamespace(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(f"/api/v1/incidents/{uuid4()}")
    assert response.status_code == 404


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_trigger_investigation_returns_actual_id():
    investigation_id = uuid4()
    app.state.investigation_service = SimpleNamespace(
        create_investigation=lambda *args, **kwargs: _async_value(SimpleNamespace(id=investigation_id)),
        investigate=lambda *args, **kwargs: _async_value(None),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(f"/api/v1/incidents/{uuid4()}/investigate")
    assert response.status_code == 202
    assert response.json()["investigation_id"] == str(investigation_id)


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_get_investigation_not_found_returns_404():
    app.state.uow_factory = lambda: _FakeUow(
        incidents_repo=SimpleNamespace(),
        investigations_repo=SimpleNamespace(get_with_traces=lambda *_: _async_value(None)),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(f"/api/v1/investigations/{uuid4()}")
    assert response.status_code == 404


async def _async_value(value):
    return value


class _FakeUow:
    def __init__(self, incidents_repo, investigations_repo):
        self.incidents = incidents_repo
        self.investigations = investigations_repo

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


def _fake_incident():
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        fingerprint="abc123",
        title="ValueError bad",
        raw_error="Traceback (most recent call last):\nValueError: bad",
        parsed_error={"error_type": "ValueError", "error_message": "bad"},
        source=LogSource.API,
        severity=Severity.MEDIUM,
        status=IncidentStatus.OPEN,
        language="python",
        framework=None,
        repo_url="owner/repo",
        branch="main",
        occurrence_count=1,
        first_seen_at=now,
        last_seen_at=now,
        metadata_={},
        created_at=now,
        updated_at=now,
        investigations=[],
    )
