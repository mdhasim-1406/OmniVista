from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from src.models.resolution import Resolution
from src.repositories.base import BaseRepository


class ResolutionRepository(BaseRepository[Resolution]):
    def __init__(self, session) -> None:
        super().__init__(session=session, model=Resolution)

    async def get_unindexed(self) -> list[Resolution]:
        stmt = select(Resolution).where(Resolution.indexed_in_vector_store.is_(False))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def mark_indexed(self, resolution_id: UUID) -> None:
        resolution = await self.get_by_id(resolution_id)
        if resolution is None:
            return
        resolution.indexed_in_vector_store = True
        await self.session.flush()
