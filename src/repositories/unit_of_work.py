from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import async_session_factory
from src.repositories.incident import IncidentRepository
from src.repositories.investigation import InvestigationRepository
from src.repositories.resolution import ResolutionRepository


class UnitOfWork:
    def __init__(self, session_factory: Callable[[], AsyncSession] = async_session_factory) -> None:
        self._session_factory = session_factory
        self.session: AsyncSession | None = None
        self.incidents: IncidentRepository
        self.investigations: InvestigationRepository
        self.resolutions: ResolutionRepository

    async def __aenter__(self) -> "UnitOfWork":
        self.session = self._session_factory()
        self.incidents = IncidentRepository(self.session)
        self.investigations = InvestigationRepository(self.session)
        self.resolutions = ResolutionRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.session is None:
            return
        if exc is not None:
            await self.rollback()
        await self.session.close()

    async def commit(self) -> None:
        if self.session is None:
            return
        await self.session.commit()

    async def rollback(self) -> None:
        if self.session is None:
            return
        await self.session.rollback()
