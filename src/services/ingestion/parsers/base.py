from __future__ import annotations

from abc import ABC, abstractmethod

from src.services.ingestion.types import ParsedError


class BaseParser(ABC):
    @abstractmethod
    def can_parse(self, raw_error: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def parse(self, raw_error: str) -> ParsedError:
        raise NotImplementedError
