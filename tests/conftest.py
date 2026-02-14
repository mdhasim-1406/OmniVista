from __future__ import annotations

import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.main import app


@pytest.fixture(scope="session")
def test_database_url() -> str:
    return os.getenv("TEST_DATABASE_URL", "postgresql+asyncpg://synapse:synapse@localhost:55432/synapse")


@pytest.fixture
async def db_session(test_database_url: str):
    engine = create_async_engine(test_database_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.rollback()
    await engine.dispose()


@pytest.fixture
async def test_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
def mock_openrouter(monkeypatch):
    class MockClient:
        async def complete(self, **kwargs):
            return type("Resp", (), {"content": "{}", "model_used": "mock", "input_tokens": 1, "output_tokens": 1, "total_tokens": 2, "latency_ms": 1})

    monkeypatch.setattr("src.main.OpenRouterClient", lambda *args, **kwargs: MockClient())


@pytest.fixture
def mock_github(monkeypatch):
    class MockGitHub:
        async def get_recent_commits(self, *args, **kwargs):
            return []

    monkeypatch.setattr("src.main.GitHubClient", lambda *args, **kwargs: MockGitHub())
