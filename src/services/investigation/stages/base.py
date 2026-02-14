from __future__ import annotations

from abc import ABC, abstractmethod

from src.services.investigation.context import StageContext


class BaseStage(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    async def should_execute(self, ctx: StageContext) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def execute(self, ctx: StageContext) -> StageContext:
        raise NotImplementedError

    @abstractmethod
    async def rollback(self, ctx: StageContext) -> None:
        raise NotImplementedError
